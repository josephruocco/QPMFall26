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
    report=openpyxl.load_workbook(ROOT/'consensus_correction/Corrected_Consensus_Baseline.xlsx',data_only=True)
    basis=report['Corrected basis']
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
    initial_nav=basis['C53'].value
    old_shares=initial_nav*start/price_input[0]
    oldcash=basis['C54'].value
    prevals=price_input@old_shares+oldcash
    nav=float(prevals[-1]);cost=.0015
    weights={basis.cell(r,2).value:basis.cell(r,16).value for r in range(6,46)}
    assert abs(nav-basis['C55'].value)<1e-6
    new=json.loads((ROOT/'rebalance_results/rebalance.json').read_text())
    targets={t['ticker']:t['rebalanced_weight'] for t in new['trades']}
    w=np.array([weights[t] for t in tickers]);target=np.array([targets[t] for t in tickers])
    prices=frames['close'].loc['2026-10-21',tickers].to_numpy()
    opening=np.floor(nav*w/prices+1e-8);openingcash=nav-opening@prices
    delta=target-w
    sells=np.where(delta < -1e-9,np.minimum(opening,np.ceil(-nav*delta/prices-1e-8)),0)
    proceeds=sells@prices
    demand=nav*np.maximum(delta,0)
    scale=min(1.,proceeds*(1-cost)/((1+cost)*demand.sum()))
    buys=np.floor(demand*scale/prices+1e-8)
    lower_nav=nav-cost*(proceeds+demand.sum())
    buys=np.minimum(buys,np.maximum(0,np.floor(.1*lower_nav/prices+1e-8)-opening+sells))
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
        capital=capital,initial_nav=initial_nav,fee_rate=cost,initial_cash=oldcash,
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
          'Source: corrected Portfolio Efficiency Report, Corrected basis tab. Holdings G and N now average all four groups, including Group 4.',
          'Group 1 September optimization uses 4% risk-free, official initial expected returns, annualized supplied XRD, staged 0.1% floors and 10% caps. Whole shares and 0.15% fees give its actual initial weights.',
          'September consensus averages corrected Group 1 and the professor’s supplied Groups 2–4. A single $10m consensus history runs through November 25; October starting weights come from that history.',
          'The original October group snapshots are retained for comparison, not spliced into performance. A consensus index uses adjusted-price units, not an invented historical ledger of combined physical shares.',
          'Consensus initial equity costs of 0.15% are deducted once from $10m. Initial cash and equity then grow continuously; the October share conversion rounds down and retains the remainder as cash.',
          'October opening shares are rounded down using raw Close. Only signal-directed net changes are traded. Sales round up and purchases down to whole shares. Fees are 0.15% on both sides.',
          'Purchases are reduced to fund fees from sale proceeds. Unchanged names are not traded. Added holdings are capped at 10% of a conservative after-cost NAV.',
          'All performance uses Yahoo Adj Close ratios, including SPY. Post-trade market values grow by adjusted-price ratios. Dividends are implicitly reinvested, not added separately. Cash earns 0%.',
          'Prices: Yahoo Finance via yfinance, downloaded December 7, 2026. Cached daily Close and Adj Close cover September 4–November 25. No splits occur in this interval.',
          'Both corrected Group 1 initialization and the efficiency report use 4% risk-free. Groups 2–4 are retained as supplied; they are not reoptimized.',
          'Report targets use sequential 1 bp funded transfers with recalculated signals. Signal log records each step. Whole-share executed weights differ slightly because of fees and rounding.',
          'October 21 is supported by Holdings!B1 and the professor\u2019s email. The protected efficiency report header still says October 30.',
          'Seven pre-rebalance reporting intervals end October 21 (the last is five days); five subsequent intervals are seven days each, ending November 25.',
          'This is a retrospective classroom simulation. The rebalance was selected from the supplied efficiency report, without using later prices.'
        ])
    (OUT/'inputs.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
    print(json.dumps(payload['controls'],indent=2))

if __name__=='__main__':run()
