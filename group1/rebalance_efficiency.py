"""Rebalance the supplied consensus portfolio using its efficiency definition."""
import argparse
import json
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from scipy.optimize import minimize, minimize_scalar, linprog


def run(source, output):
    s = openpyxl.load_workbook(source, data_only=True)['PTF Efficiency Report']
    tickers = [s.cell(r,1).value for r in range(61,101)]
    original = np.array([s.cell(r,3).value for r in range(61,101)])
    mu = np.array([s.cell(r,5).value for r in range(61,101)])
    sigma = np.array([[s.cell(r,c).value for c in range(22,62)] for r in range(7,47)]) / 10000
    assert len(set(tickers)) == 40
    np.testing.assert_allclose(sigma,sigma.T,atol=1e-14)
    assert np.linalg.eigvalsh(sigma).min() > 0
    budget = original.sum()
    upper = np.maximum(0.1,original)
    rf = s['E58'].value
    def metrics(w):
        equity = w/w.sum()
        covariances = sigma @ equity
        variance = equity @ covariances
        risk = np.sqrt(variance)
        beta = covariances / variance
        mean = equity @ mu
        psi = np.sum((mu-mean)*(beta-1)) / (risk*np.sum((beta-1)**2))
        fitted = mean + psi*risk*(beta-1)
        ineff = (mu-fitted)/np.sqrt(np.diag(sigma))
        return dict(efficiency=float(np.corrcoef(mu,fitted)[0,1]),
                    expected_return=float(w@mu+(1-w.sum())*rf),
                    volatility=float(np.sqrt(w@sigma@w)),
                    sharpe=float((w@(mu-rf))/np.sqrt(w@sigma@w)),
                    cash=float(1-w.sum()),psi=float(psi)), ineff
    baseline,_ = metrics(original)
    for address,key in [('I2','efficiency'),('E57','expected_return'),('F57','volatility'),('D2','sharpe')]:
        assert abs(baseline[key]-s[address].value)<1e-10,(address,baseline[key],s[address].value)

    # Follow the report's inefficiency ranking for an initial sequence of funded swaps.
    w=original.copy()
    steps=[]
    for step in range(200):
        before,ineff=metrics(w)
        sellers=sorted(np.flatnonzero((w>1e-10)&(ineff<0)),key=lambda i:ineff[i])
        buyers=sorted(np.flatnonzero((upper-w>1e-10)&(ineff>0)),key=lambda i:-ineff[i])
        if not sellers or not buyers:
            break
        seller,buyer=sellers[0],buyers[0]
        limit=min(w[seller],upper[buyer]-w[buyer])
        direction=np.zeros(40); direction[seller]=-1; direction[buyer]=1
        result=minimize_scalar(lambda amount:-metrics(w+amount*direction)[0]['efficiency'],
                               bounds=(0,limit),method='bounded',options={'xatol':1e-12})
        choices=[0,float(result.x),float(limit)]
        amount=max(choices,key=lambda x:metrics(w+x*direction)[0]['efficiency'])
        if metrics(w+amount*direction)[0]['efficiency']-before['efficiency']<1e-10:
            break
        w += amount*direction
        steps.append(dict(step=step+1,sell=tickers[seller],buy=tickers[buyer],weight_transferred=amount,
                          efficiency_before=before['efficiency'],efficiency_after=metrics(w)[0]['efficiency']))

    # Positive-slope efficiency is corr(mu, Sigma*w). The fractional objective
    # becomes a convex quadratic problem after fixing its positive numerator.
    centered = sigma-sigma.mean(axis=0)
    centered /= np.linalg.norm(centered)
    m = mu-mu.mean(); m /= np.linalg.norm(m)
    a = centered.T @ m
    scale = np.linalg.norm(a)
    a /= scale
    q = centered.T @ centered
    # y=w/(a'w). Bounds on w become linear homogeneous inequalities on y.
    constraint_matrix = upper[:,None]*np.ones((40,40))-budget*np.eye(40)
    initial = w/(a@w)
    result=minimize(lambda y:float(y@q@y),initial,jac=lambda y:2*q@y,
                    method='SLSQP',bounds=[(0,None)]*40,
                    constraints=[{'type':'eq','fun':lambda y:a@y-1,'jac':lambda y:a},
                                 {'type':'ineq','fun':lambda y:constraint_matrix@y,
                                  'jac':lambda y:constraint_matrix}],
                    options={'maxiter':3000,'ftol':1e-13})
    if not result.success:
        raise RuntimeError(result.message)
    y=result.x
    # A linearized subproblem gives a global first-order optimality certificate
    # for this convex QP, rather than relying solely on the solver status.
    gradient=2*q@y
    certificate=linprog(gradient,A_ub=-constraint_matrix,b_ub=np.zeros(40),
                         A_eq=a[None,:],b_eq=[1.0],bounds=[(0,None)]*40,method='highs')
    assert certificate.success
    gap=float(gradient@y-certificate.fun)
    assert gap<1e-6,gap
    final=budget*y/y.sum()
    final[np.abs(final)<1e-10]=0
    assert abs(final.sum()-budget)<1e-9
    assert (final>=0).all() and (final<=upper+1e-9).all()
    assert all(final[i]<=.1+1e-9 for i in range(40) if final[i]>original[i]+1e-9)
    final_metrics,ineff=metrics(final)
    assert final_metrics['psi']>0
    assert final_metrics['efficiency']>baseline['efficiency']
    trades=pd.DataFrame(dict(ticker=tickers,cell=[f'C{r}' for r in range(61,101)],
        original_weight=original,rebalanced_weight=final,change=final-original,
        initial_signal=[s.cell(r,16).value for r in range(61,101)],
        initial_inefficiency=[s.cell(r,14).value for r in range(61,101)],
        final_inefficiency=ineff))
    output.mkdir(parents=True,exist_ok=True)
    trades.to_csv(output/'trades.csv',index=False)
    pd.DataFrame(steps).to_csv(output/'guided_steps.csv',index=False)
    summary=dict(source=source.name,baseline=baseline,rebalanced=final_metrics,
        guided_steps=len(steps),guided_efficiency=metrics(w)[0]['efficiency'],
        convex_optimality_gap=gap,buys=float(np.maximum(final-original,0).sum()),
        sells=float(np.maximum(original-final,0).sum()),
        zero_holdings=int((final==0).sum()),
        method='Report-guided funded swaps followed by convex positive-slope efficiency optimization, with stock allocation and cash held constant.',
        constraints='No short holdings. Purchases capped at 10%. Existing oversized positions may remain but cannot increase. Cash unchanged.',
        source_date_note='Email says October 21. Report date cells say October 30 and are preserved.',
        transaction_cost_note='The supplied efficiency report has no trade-cost deduction. This is a target-weight rebalance, not an executed whole-share trade ledger.',
        trades=json.loads(trades.to_json(orient='records',double_precision=15)))
    (output/'rebalance.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='trades'},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--output',type=Path,default=Path(__file__).parent/'rebalance_results')
    args=parser.parse_args()
    run(args.source,args.output)
