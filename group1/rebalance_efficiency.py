"""Rebalance the supplied consensus portfolio using its efficiency definition."""
import argparse
import json
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd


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

    # Make small funded trades in the report's current signal order. Recalculate
    # after each accepted trade; do not run a portfolio optimizer.
    strong=float(s['N57'].value)
    threshold=float(s['P57'].value)
    increment=0.0001  # One basis point of portfolio weight per decision.
    def signal(x, holding):
        if x >= strong: return 'Strong Buy'
        if x > threshold: return 'Buy'
        if x <= -strong: return 'Strong Sell' if holding>1e-12 else 'No Sale'
        if x <= -threshold: return 'Sell' if holding>1e-12 else 'No Sale'
        return 'Hold'
    w=original.copy()
    steps=[]
    for step in range(20000):
        before,ineff=metrics(w)
        sellers=sorted(np.flatnonzero((w>1e-12)&(ineff<=-threshold)),key=lambda i:ineff[i])
        buyers=sorted(np.flatnonzero((.1-w>1e-12)&(ineff>threshold)),key=lambda i:-ineff[i])
        accepted=False
        for seller in sellers:
            for buyer in buyers:
                amount=min(increment,w[seller],.1-w[buyer])
                trial=w.copy();trial[seller]-=amount;trial[buyer]+=amount
                after,_=metrics(trial)
                if after['efficiency'] <= before['efficiency']+1e-12:continue
                steps.append(dict(step=step+1,sell=tickers[seller],buy=tickers[buyer],
                    weight_transferred=float(amount),sell_signal=signal(ineff[seller],w[seller]),
                    buy_signal=signal(ineff[buyer],w[buyer]),sell_inefficiency=float(ineff[seller]),
                    buy_inefficiency=float(ineff[buyer]),
                    efficiency_before=before['efficiency'],efficiency_after=after['efficiency']))
                w=trial;accepted=True;break
            if accepted:break
        if not accepted:break
    else:raise RuntimeError('Trade limit reached before stopping rule')
    final=w.copy()
    assert abs(final.sum()-budget)<1e-9
    assert (final>=-1e-12).all() and (final<=upper+1e-9).all()
    assert all(final[i]<=.1+1e-9 for i in range(40) if final[i]>original[i]+1e-9)
    assert all(x['buy_signal'] in ['Buy','Strong Buy'] and x['sell_signal'] in ['Sell','Strong Sell'] for x in steps)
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
        risk_free_rate=rf,trade_increment=increment,buys=float(np.maximum(final-original,0).sum()),
        sells=float(np.maximum(original-final,0).sum()),
        zero_holdings=int((final==0).sum()),
        method='Sequential 1-basis-point funded swaps, ranked by current holding inefficiency. Buy only Buy/Strong Buy and sell only Sell/Strong Sell. Recalculate after every accepted trade.',
        stopping_rule='Stop when no currently eligible pair improves efficiency with a trade of at most one basis point. This is not a global optimum.',
        source_issue='Corrected baseline averages all four September groups, replaces Group 1 with its 4% risk-free initial portfolio, and carries consensus adjusted-close values continuously to October 21. Original October group snapshots remain for comparison.',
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
