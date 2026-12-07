import fs from 'node:fs/promises';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';
const [source, results, output] = process.argv.slice(2);
if (!output) throw new Error('Usage: node build_rebalance_report.mjs source.xlsx rebalance.json output.xlsx');
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(source));
const s=wb.worksheets.getItem('PTF Efficiency Report');
const data=JSON.parse(await fs.readFile(results,'utf8'));
for(const t of data.trades){s.getRange(t.cell).values=[[t.rebalanced_weight]];if(Math.abs(t.change)>1e-9)s.getRange(t.cell).format.fill='#FFF2CC';}
wb.recalculate();
console.log((await wb.inspect({kind:'region',sheetId:s.name,range:'C56:P59',maxChars:2500})).ndjson);
for(const [cell,key] of [['I2','efficiency'],['E57','expected_return'],['F57','volatility'],['D2','sharpe']]){const val=Number(s.getRange(cell).values[0][0]);console.log(cell,val,data.rebalanced[key]);if(Math.abs(val-data.rebalanced[key])>1e-8)throw Error('Mismatch '+cell);}
const saved=s.getRange('C61').values;
const baseline=s.getRange('C58').values[0][0];
s.getRange('C61').values=[[saved[0][0]+0.001]];
wb.recalculate();
if(Math.abs(Number(s.getRange('C58').values[0][0])-(Number(baseline)-0.001))>1e-10)throw Error('Cash did not update');
s.getRange('C61').values=saved;
wb.recalculate();
await (await SpreadsheetFile.exportXlsx(wb)).save(output);
