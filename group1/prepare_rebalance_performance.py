"""Prepare auditable inputs and independent controls for portfolio performance."""
from pathlib import Path
import json
import openpyxl
import pandas as pd
import numpy as np

ROOT=Path(__file__).parent
OUT=ROOT/'rebalance_performance'

def run():
    capital=10_000_000
    report=openpyxl.load_workbook('/Users/josephruocco/Downloads/QPM COURSE - Portfolio Efficiency Report for Rebalancing.xlsx',data_only=True)
    h=report['Holdings']
    rows={h.cell(r,1).value:r for r in range(6,46)}
    tickers=sorted(rows)
    frames={k:pd.read_csv(OUT/f'prices/{k}.csv',index_col=0) for k in ['close','adjusted_close','dividends','splits']}
    assert frames['splits'].fillna(0).to_numpy().sum()==0,'Handle splits before proceeding'
    pre=['2026-09-04','2026-09-11','2026-09-18','2026-09-25','2026-10-02','2026-10-09','2026-10-16','2026-10-21']
    post=['2026-10-28','2026-11-04','2026-11-11','2026-11-18','2026-11-25']
    dates=pre+post
    price_input=frames['adjusted_close'].loc[pre,tickers].values
    start=np.array([h.cell(rows[t],14).value for t in tickers])
    old_shares=capital*start/price_input[0]
    oldcash=capital*(1-start.sum())
    prevals=price_input@old_shares+oldcash
    nav=capital;cost=.0015
    h=report['Holdings'];weights={h.cell(r,1).value:h.cell(r,7).value for r in range(6,46)}
    new=json.loads((ROOT/'rebalance_results/rebalance.json').read_text())
    targets={t['ticker']:t['rebalanced_weight'] for t in new['trades']}
    w=np.array([weights[t] for t in tickers]);target=np.array([targets[t] for t in tickers])
    prices=frames['close'].loc['2026-10-21',tickers].to_numpy()
    opening=np.floor(nav*w/prices);openingcash=nav-opening@prices
    delta=target-w
    sells=np.where(delta < -1e-9,np.minimum(opening,np.ceil(-nav*delta/prices)),0)
    proceeds=sells@prices
    demand=nav*np.maximum(delta,0)
    scale=min(1.,proceeds*(1-cost)/((1+cost)*demand.sum()))
    buys=np.floor(demand*scale/prices)
    lower_nav=nav-cost*(proceeds+demand.sum())
    buys=np.minimum(buys,np.maximum(0,np.floor(.1*lower_nav/prices)-opening+sells))
    final=opening-sells+buys
    fees=np.abs(final-opening)*prices*cost
    cash=nav-final@prices-fees.sum()
    postnav=nav-fees.sum()
    assert cash>=0 and np.all(final>=0)
    assert np.all(final[final>opening]*prices[final>opening]/postnav<=.1+1e-12)
    assert np.all(final[np.abs(delta)<=1e-9]==opening[np.abs(delta)<=1e-9])
    dividends=np.zeros((len(post),len(tickers)))
    postclose=frames['adjusted_close'].loc[post,tickers].to_numpy()
    postvalues=(postclose/price_input[-1])@(final*prices)+cash
    spy=frames['adjusted_close'].loc[dates,'SPY'].to_numpy()
    payload=dict(tickers=tickers,pre_dates=pre,post_dates=post,
        capital=capital,fee_rate=cost,initial_cash=oldcash,
        initial_shares=old_shares.tolist(),initial_prices=price_input[0].tolist(),
        pre_prices=price_input.tolist(),rebalance_prices=prices.tolist(),
        post_prices=postclose.tolist(),cumulative_dividends=dividends.tolist(),
        september_weights=start.tolist(),consensus_weights=w.tolist(),target_weights=target.tolist(),spy_adjusted=spy.tolist(),
        signal_log=pd.read_csv(ROOT/'rebalance_results/guided_steps.csv').values.tolist(),
        controls=dict(pre_values=prevals.tolist(),nav=nav,
            shares=final.tolist(),fees=float(fees.sum()),cash=float(cash),
            post_values=postvalues.tolist(),end_return=float(postvalues[-1]/capital-1),
            post_return=float(postvalues[-1]/nav-1),spy_pre_return=float(spy[7]/spy[0]-1),spy_post_return=float(spy[-1]/spy[7]-1)),
        notes=[
          'Source: professor Portfolio Efficiency Report. September 4 consensus is Holdings column N; October 21 consensus is column G.',
          'SOURCE ISSUE: N6=AVERAGE(J6:L6) and G6=AVERAGE(C6:E6) average Groups 1–3 only. Group 4 is excluded. Protected source formulas are preserved pending professor confirmation.',
          'Two separate periods each start at $10,000,000. The September consensus does not drift exactly to the October consensus (maximum gap 0.085541 percentage points). No combined return is claimed.',
          'September consensus is an already-invested index using exact weights and adjusted-price units, not physical shares. No second initial transaction fee is deducted.',
          'October opening shares are rounded down using raw Close. Only signal-directed net changes are traded. Sales round up and purchases down to whole shares. Fees are 0.15% on both sides.',
          'Purchases are reduced to fund fees from sale proceeds. Unchanged names are not traded. Added holdings are capped at 10% of a conservative after-cost NAV.',
          'All performance uses Yahoo Adj Close ratios, including SPY. Post-trade market values grow by adjusted-price ratios. Dividends are implicitly reinvested, not added separately. Cash earns 0%.',
          'Prices: Yahoo Finance via yfinance, downloaded December 7, 2026. Cached daily Close and Adj Close cover September 4–November 25. No splits occur in this interval.',
          'The efficiency report uses a 4% risk-free rate. Supplied consensus weights are not claimed to be newly optimized at 4%. The previous Group 1 zero-rate portfolio is not used.',
          'Report targets use sequential 1 bp funded transfers with recalculated signals. Signal log records each step. Whole-share executed weights differ slightly because of fees and rounding.',
          'October 21 is supported by Holdings!B1 and the professor\u2019s email. The protected efficiency report header still says October 30.',
          'Seven pre-rebalance reporting intervals end October 21 (the last is five days); five subsequent intervals are seven days each, ending November 25.',
          'This is a retrospective classroom simulation. The rebalance was selected from the supplied efficiency report, without using later prices.'
        ])
    (OUT/'inputs.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
    print(json.dumps(payload['controls'],indent=2))

if __name__=='__main__':run()
