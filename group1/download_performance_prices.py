"""Retrieve dated quotes and corporate actions for the class performance exercise."""
import json
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import numpy as np
import yfinance as yf

def run():
    base=Path(__file__).parent
    tickers=json.loads((base/'srd_update/workbook_data.json').read_text())['tickers']+['SPY']
    yf.set_tz_cache_location('/tmp/group1-yfinance-cache')
    data=yf.download(tickers,start='2026-09-04',end='2026-11-26',auto_adjust=False,
                     actions=True,repair=False,progress=False,threads=4,timeout=25)
    if data is None or data.empty:raise ValueError('Yahoo returned no data')
    data.index=pd.to_datetime(data.index).tz_localize(None).normalize()
    output=base/'rebalance_performance/prices';output.mkdir(parents=True,exist_ok=True)
    for field,name in [('Close','close'),('Adj Close','adjusted_close'),('Dividends','dividends'),('Stock Splits','splits')]:
        frame=data[field].reindex(columns=tickers)
        if field in ['Close','Adj Close']:
            required=frame.loc[['2026-09-04','2026-10-21','2026-10-28','2026-11-04','2026-11-11','2026-11-18','2026-11-25']]
            assert np.isfinite(required.to_numpy()).all() and (required>0).all().all()
        frame.to_csv(output/f'{name}.csv',index_label='date')
    (output/'sources.json').write_text(json.dumps(dict(provider='Yahoo Finance via yfinance',
        version=yf.__version__,retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
        start='2026-09-04',end_exclusive='2026-11-26',tickers=tickers,
        auto_adjust=False,repair=False),indent=2)+'\n')
    print('Downloaded',len(data),'daily observations for',len(tickers),'symbols')

if __name__=='__main__':run()
