"""Extract the professor's marked universe and updated stagger-1 SRD inputs."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

HERE = Path(__file__).resolve().parent


def prepare(source, investment_source, output, yahoo_directory=None):
    book = openpyxl.load_workbook(source, data_only=True)
    companies = book['Companies']
    records, exclusions = [], []
    for row in range(2, 51):
        values = [companies.cell(row, col).value for col in range(1, 6)]
        excluded = companies.cell(row, 1).fill.fgColor.rgb == 'FFFFCCFF'
        (exclusions if excluded else records).append([row, *values])
    tickers = [r[1] for r in records]
    if len(exclusions) != 9 or len(tickers) != 40 or len(set(tickers)) != 40:
        raise ValueError('Expected nine marked rows and forty unique retained stocks')
    sheet = book['stagger_1']
    columns = {c.value: c.column for c in sheet[87] if c.value}
    dates = pd.to_datetime([sheet.cell(r, 1).value for r in range(88, 168)])
    weights = np.array([sheet.cell(r, 2).value for r in range(172, 252)])
    raw = np.array([[sheet.cell(r, columns[t]).value for t in tickers]
                    for r in range(88, 168)], dtype=float)
    supplied = np.array([[sheet.cell(r, columns[t]).value for t in tickers]
                         for r in range(256, 336)], dtype=float)
    for start in (172, 256):
        assert list(dates) == [sheet.cell(r, 1).value for r in range(start, start + 80)]
    assert np.isfinite(weights).all() and (weights > 0).all()
    weighted = raw * weights[:, None]
    np.testing.assert_allclose(weighted, supplied, atol=1e-12, rtol=1e-12, equal_nan=True)
    complete = np.isfinite(weighted).all(axis=1)
    common = weighted[complete]
    if len(common) < 2:
        raise ValueError('Insufficient shared observations')
    covariance = np.cov(common, rowvar=False, ddof=1)
    centered = common - common.mean(axis=0)
    np.testing.assert_allclose(covariance, centered.T @ centered / (len(common)-1))
    eigenvalues = np.linalg.eigvalsh(covariance)
    assert eigenvalues.min() > -1e-12
    assert np.all(np.diag(covariance) > 0)
    initial_book = openpyxl.load_workbook(investment_source, data_only=True)
    initial = initial_book['Initial Investment']
    holdings = pd.DataFrame([
        dict(ticker=initial.cell(r,1).value, weight=initial.cell(r,2).value,
             initial_price=initial.cell(r,3).value, shares=initial.cell(r,5).value,
             invested=initial.cell(r,6).value, transaction_cost=initial.cell(r,7).value)
        for r in range(10,50)]).set_index('ticker')
    assert holdings.index.is_unique and set(tickers) == set(holdings.index)
    holdings = holdings.loc[tickers]
    px_sheet = initial_book['Weekly Prices']
    px_columns = {c.value:c.column for c in px_sheet[1] if c.value}
    price_rows = [r for r in range(2,px_sheet.max_row+1)
                  if isinstance(px_sheet.cell(r,1).value, datetime)]
    prices = pd.DataFrame([[px_sheet.cell(r,px_columns[t]).value for t in tickers]
                          for r in price_rows], columns=tickers,
                          index=pd.to_datetime([px_sheet.cell(r,1).value for r in price_rows]))
    prices = prices.loc[:'2026-10-21']
    yahoo = None
    if yahoo_directory:
        bridge = pd.read_csv(yahoo_directory/'october21_bridge.csv',index_col='ticker').loc[tickers]
        yahoo_meta = json.loads((yahoo_directory/'sources.json').read_text())
        assert yahoo_meta['target_date'] == '2026-10-21'
        np.testing.assert_allclose(bridge.class_oct16,prices.loc['2026-10-16'],rtol=1e-12)
        prices.loc[pd.Timestamp('2026-10-21')] = bridge.class_basis_oct21
        yahoo = dict(comparison=bridge.reset_index().to_dict(orient='records'),metadata=yahoo_meta)
    assert np.isfinite(prices.to_numpy()).all() and (prices > 0).all().all()
    capital, fee_rate = initial['B3'].value, initial['B4'].value
    cash = initial['B58'].value
    np.testing.assert_allclose(holdings.shares * holdings.initial_price, holdings.invested)
    np.testing.assert_allclose(holdings.invested * fee_rate, holdings.transaction_cost)
    np.testing.assert_allclose(prices.iloc[0], holdings.initial_price)
    assert abs(capital - holdings.invested.sum() - holdings.transaction_cost.sum() - cash) < 1e-6
    assert (holdings.shares >= 0).all() and (holdings.shares % 1 == 0).all()
    assert cash >= 0
    values = prices.mul(holdings.shares, axis=1)
    metadata = dict(
        source_file=source.name, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        stagger='stagger_1', stock_count=40, source_observations=80,
        shared_observations=int(complete.sum()),
        source_start=str(dates[0].date()), source_end=str(dates[-1].date()),
        common_start=str(dates[complete][0].date()), common_end=str(dates[complete][-1].date()),
        missing_by_ticker={t:int(np.isnan(raw[:,i]).sum()) for i,t in enumerate(tickers)
                           if np.isnan(raw[:,i]).any()},
        method='Sample covariance of supplied time-weighted four-week log returns, on shared complete dates; denominator n-1. No second weighting or annualization.',
        minimum_eigenvalue=float(eigenvalues.min()),
        holdings_source=investment_source.name,
        holdings_sha256=hashlib.sha256(investment_source.read_bytes()).hexdigest(),
        holdings_basis='Submitted Initial Investment!A10:G49 shares and B58 cash; fixed shares and cash, with no subsequent trades assumed.',
        holdings_cutoff='2026-10-21', latest_price_date=str(prices.index[-1].date()),
        october_21_valuation=('Class-basis adjusted prices extended using Yahoo October 16-to-21 adjusted-price ratios.'
                              if yahoo else 'Unavailable: supplied weekly prices contain Fridays only.'),
    )
    output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(raw,index=dates,columns=tickers).to_csv(output/'raw_returns.csv',index_label='date')
    pd.Series(weights,index=dates,name='time_weight').to_csv(output/'time_weights.csv',index_label='date')
    pd.DataFrame(weighted,index=dates,columns=tickers).to_csv(output/'weighted_returns.csv',index_label='date')
    pd.DataFrame(covariance,index=tickers,columns=tickers).to_csv(output/'srd1_covariance.csv',index_label='ticker')
    values.to_csv(output/'weekly_stock_values.csv',index_label='date')
    (output/'metadata.json').write_text(json.dumps(metadata,indent=2)+'\n')
    payload = dict(metadata=metadata, tickers=tickers, companies=records, exclusions=exclusions,
        dates=[d.strftime('%Y-%m-%d') for d in dates], weights=weights.tolist(),
        raw=[[float(x) if np.isfinite(x) else None for x in row] for row in raw],
        common_indices=np.flatnonzero(complete).tolist(), covariance=covariance.tolist(),
        holdings=holdings.reset_index().to_dict(orient='records'), cash=float(cash),
        capital=capital, fee_rate=fee_rate, yahoo=yahoo,
        price_dates=[d.strftime('%Y-%m-%d') for d in prices.index], prices=prices.values.tolist())
    (output/'workbook_data.json').write_text(json.dumps(payload,allow_nan=False)+'\n')
    print(json.dumps(metadata,indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('investment_source',type=Path)
    parser.add_argument('--output',type=Path,default=HERE/'srd_update')
    parser.add_argument('--yahoo-directory',type=Path)
    args = parser.parse_args()
    prepare(args.source,args.investment_source,args.output,args.yahoo_directory)
