"""Audit the five requested corrections in the saved deliverables."""
from pathlib import Path
import json
import openpyxl
import numpy as np
import pandas as pd
R=Path(__file__).parent
report=R/'rebalance_results/Group1_Portfolio_Efficiency_Rebalanced.xlsx'
performance=R/'rebalance_performance/Group1_Rebalance_Performance.xlsx'
rf=json.loads((R/'portfolio_results_rf4/metadata.json').read_text())
assert rf['risk_free_rate']==.04
f=openpyxl.load_workbook(report);w=openpyxl.load_workbook(report,data_only=True)
p=openpyxl.load_workbook(performance,data_only=True)
original=openpyxl.load_workbook('/Users/josephruocco/Downloads/QPM COURSE - Portfolio Efficiency Report for Rebalancing.xlsx',data_only=True)
h=f['Holdings'];b=w['Corrected basis'];s=w['PTF Efficiency Report']
for r in [3,*range(6,46)]:
 assert h[f'G{r}'].value==f'=AVERAGE(C{r}:F{r})'
 assert h[f'N{r}'].value==f'=AVERAGE(J{r}:M{r})'
for i,r in enumerate(range(6,46)):
 assert abs(b.cell(r,11).value-np.mean([b.cell(r,c).value for c in range(7,11)]))<1e-12
 assert abs(s.cell(7+i,3).value-b.cell(r,16).value)<1e-12
 # All supplied groups other than Group 1 retain their original September allocations.
 for c in range(8,11):assert b.cell(r,c).value==original['Holdings'].cell(r,c+3).value
for row in original['PTF Efficiency Report'].iter_rows(min_col=22,min_row=7,max_row=46):
 for c in row:
  got=s[c.coordinate].value
  if isinstance(c.value,(int,float)):assert abs(c.value-got)<1e-12,(c.coordinate,c.value,got)
  else:assert c.value==got,(c.coordinate,c.value,got)
for book in [w,p]:
 assert not [(sh.title,c.coordinate,c.value) for sh in book for row in sh for c in row if c.data_type=='e']
payload=json.loads((R/'rebalance_performance/inputs.json').read_text())
adj=pd.read_csv(R/'rebalance_performance/prices/adjusted_close.csv',index_col=0)
for j,dt in enumerate(payload['pre_dates']+payload['post_dates']):
 for i,t in enumerate(payload['tickers']):assert abs(p['Prices'].cell(6+j,3+i).value-adj.loc[dt,t])<1e-10
 assert abs(p['Prices'].cell(6+j,43).value-adj.loc[dt,'SPY'])<1e-10
np.testing.assert_allclose([p['Weekly performance'].cell(r,7).value for r in range(6,19)],payload['controls']['pre_values']+payload['controls']['post_values'],atol=1e-7,rtol=0)
assert abs(p['Trades']['C48'].value-p['Initial holdings']['M49'].value)<1e-7
assert abs(p['Trades']['C54'].value)<1e-7 and abs(p['Trades']['C55'].value)<1e-7
for i,t in enumerate(payload['tickers']):
 r=6+i
 assert p['Trades'].cell(r,10).value==payload['controls']['shares'][i]
 if t=='KO':assert p['Trades'].cell(r,10).value==0
 if p['Trades'].cell(r,11).value>0:assert p['Trades'].cell(r,16).value<=.1+1e-10
steps=pd.read_csv(R/'rebalance_results/guided_steps.csv')
assert steps.sell_signal.isin(['Sell','Strong Sell']).all()
assert steps.buy_signal.isin(['Buy','Strong Buy']).all()
assert (steps.efficiency_after>steps.efficiency_before).all()
assert (steps.sell_inefficiency<=-s['P57'].value).all() and (steps.buy_inefficiency>s['P57'].value).all()
print(json.dumps(dict(four_groups=True,initial_risk_free_rate=rf['risk_free_rate'],continuous_consensus=True,signal_steps=len(steps),adjusted_prices_verified=True,source_risk_matrices_unchanged=True,efficiency_before=s['I1'].value,efficiency_after=s['I2'].value,full_period_return=p['Summary']['C8'].value),indent=2))
