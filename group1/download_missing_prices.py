"""Download October 21 quotes and bridge adjusted prices to the class price basis."""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

HERE = Path(__file__).resolve().parent
ANCHOR = '2026-10-16'
TARGET = '2026-10-21'


def run():
    payload = json.loads((HERE/'srd_update/workbook_data.json').read_text())
    tickers = payload['tickers'] + ['SPY']
    yf.set_tz_cache_location('/tmp/group1-yfinance-cache')
    data = yf.download(tickers, start=ANCHOR, end='2026-10-22', interval='1d',
                       auto_adjust=False, actions=True, repair=False,
                       progress=False, threads=4, timeout=20)
    if data is None or data.empty:
        raise ValueError('Yahoo returned no price data')
    data.index = pd.to_datetime(data.index).tz_localize(None).normalize()
    close = data['Close'].reindex(columns=tickers)
    adjusted = data['Adj Close'].reindex(columns=tickers)
    for frame in (close, adjusted):
        requested = frame.loc[[ANCHOR,TARGET]]
        if not np.isfinite(requested.to_numpy()).all() or (requested <= 0).any().any():
            raise ValueError('Missing or invalid anchor/target prices; no filling permitted')
    class_anchor = pd.Series(payload['prices'][payload['price_dates'].index(ANCHOR)],
                             index=payload['tickers'])
    comparison = pd.DataFrame({
        'class_oct16': class_anchor,
        'yahoo_close_oct16': close.loc[ANCHOR],
        'yahoo_adj_close_oct16': adjusted.loc[ANCHOR],
        'yahoo_close_oct21': close.loc[TARGET],
        'yahoo_adj_close_oct21': adjusted.loc[TARGET],
    }).reindex(payload['tickers'])
    comparison['adjusted_price_ratio'] = comparison.yahoo_adj_close_oct21 / comparison.yahoo_adj_close_oct16
    comparison['class_basis_oct21'] = comparison.class_oct16 * comparison.adjusted_price_ratio
    comparison['anchor_adjustment_factor'] = comparison.class_oct16 / comparison.yahoo_adj_close_oct16
    actions = []
    for field in ('Dividends','Stock Splits','Capital Gains'):
        if field in data.columns.get_level_values(0):
            for day,row in data[field].loc['2026-10-19':TARGET].iterrows():
                for ticker,value in row.items():
                    if pd.notna(value) and value != 0:
                        actions.append(dict(date=str(day.date()),ticker=ticker,field=field,value=float(value)))
    output = HERE/'srd_update/yahoo_prices'
    output.mkdir(exist_ok=True)
    close.to_csv(output/'close.csv', index_label='date')
    adjusted.to_csv(output/'adjusted_close.csv', index_label='date')
    comparison.to_csv(output/'october21_bridge.csv', index_label='ticker')
    meta = dict(provider='Yahoo Finance via yfinance',yfinance_version=yf.__version__,
                retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
                anchor_date=ANCHOR,target_date=TARGET,start=ANCHOR,end_exclusive='2026-10-22',
                auto_adjust=False,repair=False,tickers=tickers,
                method='Class Oct16 price * Yahoo adjusted close Oct21 / Yahoo adjusted close Oct16. This continues the class adjusted-price series on its existing scale; it is not a raw closing quote.',
                corporate_actions_after_anchor=actions)
    (output/'sources.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(comparison.to_string())
    print(json.dumps(meta,indent=2))


if __name__ == '__main__':
    run()
