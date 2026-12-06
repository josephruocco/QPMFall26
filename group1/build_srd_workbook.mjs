import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';

const input = process.argv[2];
const output = process.argv[3];
if (!input || !output) throw new Error('Usage: build_srd_workbook.mjs workbook_data.json output.xlsx');
const d = JSON.parse(await fs.readFile(input, 'utf8'));
const wb = Workbook.create();
const names = ['SRD 1', 'Holdings', 'Weighted returns', 'Raw returns', 'Companies', 'Weekly prices'];
if(d.yahoo) names.push('Yahoo price bridge');
const sheets = Object.fromEntries(names.map(name => [name, wb.worksheets.add(name)]));
const col = n => { let s=''; for (;n;n=Math.floor((n-1)/26)) s=String.fromCharCode(65+(n-1)%26)+s; return s; };
const date = s => new Date(`${s}T00:00:00Z`);
const count=d.price_dates.length, endHold=col(5+count), endWeight=col(1+count);
function base(sheet, end, title) {
  sheet.getRange(`A1:${end}`).format.font = {name:'Arial',size:11,color:'#000000'};
  sheet.getRange(`A1:${end}`).format.rowHeight = 21;
  sheet.getRange(`A1:${end}`).format.columnWidth = 14;
  sheet.getRange('A2').values = [[title]];
  sheet.getRange('A2').format.font = {name:'Arial',size:15,bold:true};
  sheet.showGridLines = true;
}
function header(sheet, range) {
  sheet.getRange(range).format = {fill:'#EDEDED',font:{bold:true},wrapText:true,rowHeight:34};
}
const cov=sheets['SRD 1'];
base(cov,'AO54','Group 1 SRD covariance matrix');
cov.getRange('A5:AO5').values=[['Ticker',...d.tickers]];
header(cov,'A5:AO5');
cov.getRange('A6').values=[['Std. deviation']];
cov.getRange('A7:A46').values=d.tickers.map(t=>[t]);
const first=6+d.common_indices[0], last=6+d.common_indices.at(-1);
assert.equal(last-first+1,d.common_indices.length,'Common sample must be contiguous');
cov.getRange('B7:AO46').formulas=d.tickers.map((_,i)=>d.tickers.map((_,j)=>
  `=COVARIANCE.S('Weighted returns'!${col(i+2)}${first}:${col(i+2)}${last},'Weighted returns'!${col(j+2)}${first}:${col(j+2)}${last})`));
cov.getRange('B6:AO6').formulas=[d.tickers.map((_,i)=>`=SQRT(${col(i+2)}${i+7})`)];
cov.getRange('B7:AO46').setNumberFormat('0.00000000');
cov.getRange('B6:AO6').setNumberFormat('0.00%');
cov.getRange('A49:A54').values=[
  ['Four-week time-weighted log-return units. Covariance is not annualized.'],
  ['Sample covariance on 71 shared dates: May 12, 2021 to September 23, 2026. Denominator: 70.'],
  ['Source has 80 dates. DOCN lacks the first nine; those dates are excluded for every stock.'],
  ['Supplied time weights are applied once. They are not renormalized after filtering dates.'],
  ['This is Group 1 / stagger_1 SRD, for combining with the other groups. It is not the combined XRD.'],
  ['No factor residualization or new optimization is applied in this update.']];
for(let i=0;i<40;i++) cov.getCell(i+6,i+1).format.font.bold=true;

const raw=sheets['Raw returns'];
base(raw,'AP90','Source four-week log returns and time weights');
raw.getRange('A3').values=[[`Source: ${d.metadata.source_file}, stagger_1!A87:BJ167 and A171:B251.`]];
raw.getRange('A5:AP5').values=[['Date','Time weight',...d.tickers]];
header(raw,'A5:AP5');
raw.getRange('A6:AP85').values=d.raw.map((row,i)=>[date(d.dates[i]),d.weights[i],...row]);
raw.getRange('A6:A85').setNumberFormat('mm/dd/yyyy');
raw.getRange('B6:B85').setNumberFormat('0.000000');
raw.getRange('C6:AP85').setNumberFormat('0.00000000');
raw.getRange('A88').values=[['Blank DOCN returns are unavailable pre-listing observations, not zero returns.']];

const weighted=sheets['Weighted returns'];
base(weighted,'AO89','Time-weighted four-week log returns');
weighted.getRange('A5:AO5').values=[['Date',...d.tickers]];
header(weighted,'A5:AO5');
weighted.getRange('A6:A85').formulas=d.dates.map((_,i)=>[`='Raw returns'!A${i+6}`]);
weighted.getRange('B6:AO85').formulas=d.raw.map((row,i)=>row.map((_,j)=>
  `=IF(ISNUMBER('Raw returns'!${col(j+3)}${i+6}),'Raw returns'!${col(j+3)}${i+6}*'Raw returns'!$B${i+6},"")`));
weighted.getRange('A6:A85').setNumberFormat('mm/dd/yyyy');
weighted.getRange('B6:AO85').setNumberFormat('0.00000000');
weighted.getRange('A88').values=[['Covariance uses rows 15–85 only, the common sample across all 40 stocks.']];

const companies=sheets.Companies;
base(companies,'G57','Company selection');
companies.getRange('A3').values=[[`Source: ${d.metadata.source_file}, Companies!A2:E50. Marked pink rows excluded.`]];
companies.getRange('A5:G5').values=[['Source row','Ticker','Company','Country','Sector','Currency','Treatment']];
header(companies,'A5:G5');
const records=[...d.companies.map(r=>[...r,'Keep']),...d.exclusions.map(r=>[...r,'Exclude marked row'])].sort((a,b)=>a[0]-b[0]);
companies.getRange('A6:G54').values=records;
companies.getRange('C1:C57').format.columnWidth=49;
companies.getRange('D1:E57').format.columnWidth=24;
companies.getRange('G1:G57').format.columnWidth=24;
companies.getRange('A56').values=[['49 source rows minus 9 marked rows = 40 unique stocks. SPY and sector/FX factors are not stocks in this matrix.']];

const prices=sheets['Weekly prices'];
base(prices,'AO15','Weekly source prices');
prices.getRange('A3').values=[[`Source: ${d.metadata.holdings_source}, Weekly Prices!A1:AS8, matched by ticker.`]];
prices.getRange('A5:AO5').values=[['Date',...d.tickers]];
header(prices,'A5:AO5');
prices.getRange(`A6:AO${5+count}`).values=d.prices.map((row,i)=>[date(d.price_dates[i]),...row]);
prices.getRange(`A6:A${5+count}`).setNumberFormat('mm/dd/yyyy');
prices.getRange(`B6:AO${5+count}`).setNumberFormat('0.0000');
prices.getRange('A15').values=[[d.yahoo ? 'October 21 values link to the Yahoo price bridge, extending the class adjusted-price scale.' : 'October 21 is a Wednesday. Latest supplied price date on or before the cutoff: October 16.']];
if(d.yahoo) {
  const bridge=sheets['Yahoo price bridge'];
  base(bridge,'H53','October 21 adjusted-price extension');
  const retrieved = new Date(d.yahoo.metadata.retrieved_at_utc).toLocaleString('en-US',{timeZone:'America/New_York',timeZoneName:'short'});
  bridge.getRange('A3').values=[['Source: Yahoo Finance via yfinance, downloaded '+retrieved+'.']];
  bridge.getRange('A5:H5').values=[['Ticker','Class Oct 16','Yahoo Close Oct 16','Yahoo Adj Close Oct 16','Yahoo Close Oct 21','Yahoo Adj Close Oct 21','Adjusted-price ratio','Class-basis Oct 21']];
  header(bridge,'A5:H5'); bridge.getRange('A5:H5').format.rowHeight=52;
  bridge.getRange('B1:H53').format.columnWidth=20;
  bridge.getRange('A6:F45').values=d.yahoo.comparison.map(r=>[r.ticker,r.class_oct16,r.yahoo_close_oct16,r.yahoo_adj_close_oct16,r.yahoo_close_oct21,r.yahoo_adj_close_oct21]);
  bridge.getRange('G6:H45').formulas=d.yahoo.comparison.map((_,i)=>[`=F${i+6}/D${i+6}`,`=B${i+6}*G${i+6}`]);
  bridge.getRange('B6:H45').setNumberFormat('0.000000');
  bridge.getRange('A48:A51').values=[
    ['Class-basis Oct 21 = class Oct 16 price × Yahoo adjusted close Oct 21 / Yahoo adjusted close Oct 16.'],
    ['This preserves the existing class price scale. It is not a raw closing quote or a new share purchase.'],
    ['Yahoo reports no dividends, stock splits or capital gains from October 19 through October 21 for these stocks.'],
    ['Historical adjusted prices can change after later corporate actions. The overlapping date prevents a scale break.']];
  prices.getRange(`B${5+count}:AO${5+count}`).formulas=[d.tickers.map((t)=>`='Yahoo price bridge'!H${d.yahoo.comparison.findIndex(r=>r.ticker===t)+6}`)];
}

const h=sheets.Holdings;
base(h,'M110','Group 1 holdings: October 21 cutoff');
h.getRange('A3').values=[[`Source: ${d.metadata.holdings_source}, Initial Investment!A10:G49 and B58.`]];
h.getRange('A4').values=[[d.yahoo ? 'Friday valuations through October 16, plus the October 21 cutoff valuation in USD.' : 'Weekly valuations available through October 16 only.']];
h.getRange(`A5:${endHold}5`).values=[['Ticker','Shares','Initial price','Initial stock value','Initial fees',...d.price_dates.map(date)]];
header(h,`A5:${endHold}5`); h.getRange(`F5:${endHold}5`).setNumberFormat('mm/dd/yyyy');
const sorted=[...d.holdings].sort((a,b)=>a.ticker.localeCompare(b.ticker));
h.getRange('A6:E45').values=sorted.map(r=>[r.ticker,r.shares,r.initial_price,r.invested,r.transaction_cost]);
h.getRange(`F6:${endHold}45`).formulas=sorted.map((r,i)=>d.price_dates.map((_,j)=>
  `=$B${i+6}*'Weekly prices'!${col(d.tickers.indexOf(r.ticker)+2)}${j+6}`));
h.getRange('A47').values=[['Cash']];
h.getRange('D47').values=[[d.cash]];
h.getRange(`F47:${endHold}47`).formulas=[d.price_dates.map(()=> '=$D$47')];
h.getRange('A48').values=[['Total value']];
h.getRange(`D48:${endHold}48`).formulas=[Array.from({length:count+2},(_,j)=>`=SUM(${col(j+4)}6:${col(j+4)}47)`)];
h.getRange('A50:A53').values=[
  ['Share counts and cash are carried forward unchanged; no subsequent trades or separate cash flows are assumed.'],
  [d.yahoo ? 'October 21 is an additional Wednesday cutoff, not a full weekly interval.' : 'Weekly dollar values use the seven available Friday dates through October 16.'],
  [d.yahoo ? 'October 21 values use the Yahoo adjusted-price extension shown on Yahoo price bridge.' : 'October 21 share counts equal the listed shares under this assumption. October 21 values and weights require that day’s prices.'],
  ['Initial values plus cash exclude transaction costs. Cash is included in each portfolio valuation and weight denominator.']];
h.getRange('A56').values=[['Weekly portfolio weights']]; h.getRange('A56').format.font.bold=true;
h.getRange(`A58:${endWeight}58`).values=[['Ticker',...d.price_dates.map(date)]];
header(h,`A58:${endWeight}58`); h.getRange(`B58:${endWeight}58`).setNumberFormat('mm/dd/yyyy');
h.getRange('A59:A98').formulas=sorted.map((_,i)=>[`=A${i+6}`]);
h.getRange(`B59:${endWeight}98`).formulas=sorted.map((_,i)=>d.price_dates.map((_,j)=>`=${col(j+6)}${i+6}/${col(j+6)}$48`));
h.getRange('A100:A101').values=[['Cash'],['Total']];
h.getRange(`B100:${endWeight}100`).formulas=[d.price_dates.map((_,j)=>`=${col(j+6)}47/${col(j+6)}48`)];
h.getRange(`B101:${endWeight}101`).formulas=[d.price_dates.map((_,j)=>`=SUM(${col(j+2)}59:${col(j+2)}100)`)];
h.getRange(`B59:${endWeight}101`).setNumberFormat('0.000%');
h.getRange('B6:B45').setNumberFormat('#,##0');
h.getRange(`C6:${endHold}48`).setNumberFormat('#,##0.00');
h.getRange(`C1:${endHold}110`).format.columnWidth=18;
h.getRange(`A48:${endHold}48`).format.font.bold=true;
h.getRange('A105:B107').values=[['Initial capital',d.capital],['Transaction cost rate',d.fee_rate],['Capital reconciliation',null]];
h.getRange('B106').setNumberFormat('0.00%');
h.getRange('B107').formulas=[['=B105-D48-E48']];
h.getRange('B105').setNumberFormat('#,##0.00');
h.getRange('B107').setNumberFormat('0.00');

wb.recalculate();
const actual=cov.getRange('B7:AO46').values;
for(let i=0;i<40;i++)for(let j=0;j<40;j++) assert.ok(Math.abs(actual[i][j]-d.covariance[i][j])<1e-11);
assert.ok(Math.abs(h.getRange('B107').values[0][0])<1e-6);
for(const v of h.getRange(`B101:${endWeight}101`).values[0]) assert.ok(Math.abs(v-1)<1e-12);
// Verify input changes flow through the weights and covariance, then restore.
const old=raw.getRange('C85').values[0][0];
const oldVariance=actual[0][0];
raw.getRange('C85').values=[[old+0.01]]; wb.recalculate();
assert.notEqual(cov.getRange('B7').values[0][0],oldVariance);
raw.getRange('C85').values=[[old]]; wb.recalculate();
assert.ok(Math.abs(cov.getRange('B7').values[0][0]-oldVariance)<1e-12);
if(d.yahoo) {
  const cell=sheets['Yahoo price bridge'].getRange('F6');
  const original=cell.values[0][0], total=h.getRange(`${endHold}48`).values[0][0];
  cell.values=[[original*1.01]]; wb.recalculate();
  assert.ok(h.getRange(`${endHold}48`).values[0][0]>total);
  cell.values=[[original]]; wb.recalculate();
  assert.ok(Math.abs(h.getRange(`${endHold}48`).values[0][0]-total)<1e-6);
}
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:10},summary:'Formula errors'})).ndjson);
await fs.mkdir(path.dirname(output),{recursive:true});
for (const [name,range] of [['Holdings',`I4:${endHold}15`],['Weekly prices',`A5:F${5+count}`],...(d.yahoo ? [['Yahoo price bridge','A1:H13']] : [])]) {
  const preview=await wb.render({sheetName:name,range,scale:1,format:'png'});
  await fs.writeFile(path.join(path.dirname(output),`${name.replaceAll(' ','_')}.png`),new Uint8Array(await preview.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(output);
console.log(JSON.stringify({output,stocks:40,sharedObservations:d.common_indices.length,covarianceMaxError:Math.max(...actual.flatMap((r,i)=>r.map((v,j)=>Math.abs(v-d.covariance[i][j])))),latestValue:h.getRange(`${endHold}48`).values[0][0]}));
