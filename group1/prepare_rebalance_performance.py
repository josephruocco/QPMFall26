"""Prepare auditable inputs and independent controls for portfolio performance."""
from pathlib import Path
import json
import openpyxl
import pandas as pd
import numpy as np

ROOT=Path(__file__).parent
OUT=ROOT/'rebalance_performance'

def run():
    prior=json.loads((ROOT/'srd_update/workbook_data.json').read_text())
    report=openpyxl.load_workbook('/Users/josephruocco/Downloads/QPM COURSE - Portfolio Efficiency Report for Rebalancing.xlsx',data_only=True)
    initial=openpyxl.load_workbook('/Users/josephruocco/Downloads/Group1_MaxSR_Initial_Investment.xlsx',data_only=True)
    s=initial['Initial Investment']
    old={s.cell(r,1).value:dict(shares=s.cell(r,5).value,price=s.cell(r,3).value) for r in range(10,50)}
    tickers=sorted(prior['tickers']);assert set(tickers)==set(old)
    frames={k:pd.read_csv(OUT/f'prices/{k}.csv',index_col=0) for k in ['close','adjusted_close','dividends','splits']}
    assert frames['splits'].fillna(0).to_numpy().sum()==0,'Handle splits before proceeding'
    pre=['2026-09-04','2026-09-11','2026-09-18','2026-09-25','2026-10-02','2026-10-09','2026-10-16','2026-10-21']
    post=['2026-10-28','2026-11-04','2026-11-11','2026-11-18','2026-11-25']
    dates=pre+post
    supplied=pd.DataFrame(prior['prices'],index=prior['price_dates'],columns=prior['tickers'])
    price_input=supplied.loc[pre,tickers].values
    old_shares=np.array([old[t]['shares'] for t in tickers]);oldcash=prior['cash']
    prevals=price_input@old_shares+oldcash
    nav=float(prevals[-1]);cost=.0015
    h=report['Holdings'];weights={h.cell(r,1).value:h.cell(r,7).value for r in range(6,46)}
    new=json.loads((ROOT/'rebalance_results/rebalance.json').read_text())
    targets={t['ticker']:t['rebalanced_weight'] for t in new['trades']}
    w=np.array([weights[t] for t in tickers]);target=np.array([targets[t] for t in tickers])
    prices=frames['close'].loc['2026-10-21',tickers].to_numpy()
    opening=np.floor(nav*w/prices);openingcash=nav-opening@prices
    # A conservative fee reserve guarantees funding even before share rounding.
    reserve=nav*cost*(w.sum()+target.sum())
    investable=nav-reserve
    final=np.floor(investable*target/prices)
    fees=np.abs(final-opening)*prices*cost
    cash=nav-final@prices-fees.sum()
    postnav=nav-fees.sum()
    assert cash>=0 and np.all(final>=0)
    assert np.all(final[final>opening]*prices[final>opening]/postnav<=.1+1e-12)
    dividends=frames['dividends'].loc['2026-10-22':,tickers].cumsum().reindex(post).to_numpy()
    postclose=frames['close'].loc[post,tickers].to_numpy()
    postvalues=postclose@final+cash+dividends@final
    # Dividend entitlements are accrued on ex-date; they are not described as settled cash.
    spy=frames['adjusted_close'].loc[dates,'SPY'].to_numpy()
    payload=dict(tickers=tickers,pre_dates=pre,post_dates=post,
        capital=prior['capital'],fee_rate=cost,initial_cash=oldcash,
        initial_shares=old_shares.tolist(),initial_prices=[old[t]['price'] for t in tickers],
        pre_prices=price_input.tolist(),rebalance_prices=prices.tolist(),
        post_prices=postclose.tolist(),cumulative_dividends=dividends.tolist(),
        consensus_weights=w.tolist(),target_weights=target.tolist(),spy_adjusted=spy.tolist(),
        controls=dict(pre_values=prevals.tolist(),nav=nav,fee_reserve=reserve,
            shares=final.tolist(),fees=float(fees.sum()),cash=float(cash),
            post_values=postvalues.tolist(),end_return=float(postvalues[-1]/prior['capital']-1),
            post_return=float(postvalues[-1]/nav-1),spy_return=float(spy[-1]/spy[0]-1)),
        notes=[
          'Group 1 submitted whole-share holdings and supplied price history are retained through October 21.',
          'October 21 missing prices use the previously checked Yahoo adjusted-price bridge to the class series.',
          'At October 21 the same portfolio value is assigned to the professor\u2019s consensus weights, with opening shares rounded down. This administrative handoff is not a historical trade and carries no fee.',
          'Rebalance prices are Yahoo unadjusted closing prices. New shares are rounded down. A 0.15% fee applies to both purchases and sales.',
          'A conservative fee reserve equals 0.15% of the sum of starting and target equity allocations. Unused reserve and rounding balances remain in cash.',
          'After October 21, shares are held fixed. Dividends are accrued as receivables on ex-date, not reinvested. Settled cash earns 0% in this simulation.',
          'SPY uses adjusted-close total returns without trading fees. Group 1 pre-rebalance values retain the supplied class price convention.',
          'October 21 is supported by Holdings!B1 and the professor\u2019s email. The protected efficiency report header still says October 30.',
          'Seven pre-rebalance reporting intervals end October 21 (the last is five days); five subsequent intervals are seven days each, ending November 25.',
          'This is a retrospective classroom simulation. The rebalance was selected from the supplied efficiency report, without using later prices.'
        ])
    (OUT/'inputs.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
    print(json.dumps(payload['controls'],indent=2))

if __name__=='__main__':run()
