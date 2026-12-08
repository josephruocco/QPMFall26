"""Collect source data for the four-group consensus correction."""
from pathlib import Path
import json
import pandas as pd
import openpyxl
R=Path(__file__).parent
source='/Users/josephruocco/Downloads/QPM COURSE - Portfolio Efficiency Report for Rebalancing.xlsx'
h=openpyxl.load_workbook(source,data_only=True)['Holdings']
w=pd.read_csv(R/'portfolio_results_rf4/weights.csv')
w=w[w.stage==w.stage.max()].set_index('ticker').weight
prices={k:pd.read_csv(R/f'rebalance_performance/prices/{k}.csv',index_col=0) for k in ['close','adjusted_close']}
rows=[]
for r in range(6,46):
 t=h.cell(r,1).value
 rows.append([t,float(w[t]),float(prices['close'].loc['2026-09-04',t]),
              *[h.cell(r,c).value for c in [11,12,13]],
              float(prices['adjusted_close'].loc['2026-09-04',t]),float(prices['adjusted_close'].loc['2026-10-21',t])])
out=R/'consensus_correction';out.mkdir(exist_ok=True)
(out/'inputs.json').write_text(json.dumps(dict(source=source,rows=rows,stages=pd.read_csv(R/'portfolio_results_rf4/stages.csv').to_dict('records')),indent=2)+'\n')
