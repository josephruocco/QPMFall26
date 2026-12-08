import fs from 'node:fs/promises';
import {FileBlob,SpreadsheetFile} from '@oai/artifact-tool';
const [input,output]=process.argv.slice(2),d=JSON.parse(await fs.readFile(input,'utf8'));
const w=await SpreadsheetFile.importXlsx(await FileBlob.load(d.source));
const h=w.worksheets.getItem('Holdings'),s=w.worksheets.getItem('PTF Efficiency Report'),b=w.worksheets.add('Corrected basis');
const v=(a,x)=>b.getRange(a).values=[[x]],f=(a,x)=>b.getRange(a).formulas=[[/^[GP][0-9]+$/.test(a)&&x.includes('/')?`=IFERROR(${x.slice(1)},"n.a.")`:x]];
b.getRange('A1:P75').format.font={name:'Helvetica Neue',size:10};b.getRange('A1:P75').format.verticalAlignment='center';b.getRange('B1:P75').format.columnWidth=17;b.getRange('A1:A75').format.columnWidth=2.83203125;b.getRange('B6:P45').format.rowHeight=14;
v('B2','Corrected four-group consensus');b.getRange('B2').format.font={bold:true,size:14};b.getRange('B2:P2').format.borders={bottom:{style:'thin',color:'#D9D9D9'}};
b.getRange('B5:P5').values=[['Ticker','G1 target (4% rf)','Sep 4 Close','G1 shares','G1 stock value','G1 actual weight','Group 2 weight','Group 3 weight','Group 4 weight','Consensus weight','Sep 4 Adj Close','Oct 21 Adj Close','Consensus start value','Oct 21 total-return value','Oct 21 weight']];
b.getRange('B5:P5').format.fill='#F2F2F2';b.getRange('B5:P5').format.font.bold=true;b.getRange('B5:P5').format.wrapText=true;b.getRange('B5:P5').format.rowHeight=42;
d.rows.forEach((row,i)=>{const r=6+i,[ticker,target,close,g2,g3,g4,a0,a1]=row;
 for(const [c,x]of Object.entries({B:ticker,C:target,D:close,H:g2,I:g3,J:g4,L:a0,M:a1}))v(`${c}${r}`,x);
 for(const [c,x]of Object.entries({E:`=ROUNDDOWN($C$48*C${r}*(1-$C$57)/D${r},0)`,F:`=E${r}*D${r}`,G:`=F${r}/$C$50`,K:`=AVERAGE(G${r}:J${r})`,N:`=K${r}*$C$53`,O:`=N${r}*M${r}/L${r}`,P:`=O${r}/$C$55`}))f(`${c}${r}`,x);
 h.getRange(`J${r}`).formulas=[[`='Corrected basis'!G${r}`]];
 h.getRange(`N${r}`).formulas=[[`=AVERAGE(J${r}:M${r})`]];
 h.getRange(`G${r}`).formulas=[[`=AVERAGE(C${r}:F${r})`]];
 s.getRange(`C${7+i}`).formulas=[[`='Corrected basis'!P${r}`]];
 s.getRange(`C${61+i}`).formulas=[[`='Corrected basis'!P${r}`]];
});
h.getRange('N3').formulas=[['=AVERAGE(J3:M3)']];h.getRange('G3').formulas=[['=AVERAGE(C3:F3)']];
const controls=[['Initial capital',10000000],['Group 1 initial fees','=SUM(F6:F45)*C57'],['Group 1 after-fee NAV','=C48-C49'],['Group 1 cash','=C50-SUM(F6:F45)'],['Consensus stock weight','=SUM(K6:K45)'],['Consensus after-fee NAV','=C48/(1+C57*C52)'],['Consensus cash','=C53*(1-C52)'],['Consensus October NAV','=SUM(O6:O45)+C54'],['Consensus initial fees','=C48-C53'],['Transaction rate',.0015],['Risk-free rate',.04]];
controls.forEach(([label,x],i)=>{v(`B${48+i}`,label);typeof x==='string'?f(`C${48+i}`,x):v(`C${48+i}`,x);});
b.getRange('B48:B58').format.columnWidth=26;b.getRange('C48:C56').setNumberFormat('#,##0.00');b.getRange('C52').setNumberFormat('0.000%');b.getRange('C57:C58').setNumberFormat('0.00%');
for(const c of ['C','G','H','I','J','K','P'])b.getRange(`${c}6:${c}45`).setNumberFormat('0.000%');for(const c of ['D','F','L','M','N','O'])b.getRange(`${c}6:${c}45`).setNumberFormat('#,##0.0000');b.getRange('E6:E45').setNumberFormat('#,##0');
const notes=[
'Correction: Group 1 is rerun at 4% risk-free using official initial expected returns and 13 times the supplied four-week XRD covariance. Initial stage bounds are 0%; add 0.1% floors and 10% caps for violations.',
'Group 1 whole shares and 0.15% initial costs produce actual initial weights. Groups 2–4 retain the professor’s supplied September weights. Consensus is the arithmetic average of all four groups.',
'Both consensus formulas on Holdings now include Group 4. The original October group snapshots remain for comparison; their average does not define the rebuilt history.',
'A continuous consensus is rebuilt from September 4 using adjusted-close growth and unchanged cash. The report’s starting weights link to its October 21 weights here, not to inconsistent supplied October snapshots.',
'The consensus is an index of averaged allocations, with implied adjusted-price units. Its initial 0.15% equity cost is deducted once. It is not a reconstruction of four groups’ exact physical shares.',
'Sources: professor Portfolio Efficiency Report (Groups 2–4 and risk model); QPM Student Stock Picks.xlsx (initial forecasts); XRD Covariance Matrix (1).xlsx (initial risk); cached Yahoo daily Close/Adj Close, retrieved Dec 7, 2026.',
'Report XRD covariance, correlation, forecasts and thresholds are unchanged. This correction intentionally replaces starting holdings; the report header remains as supplied (October 30), while the assignment uses October 21.',
'Stage 0/1/2 annual max-Sharpe results at 4% risk-free appear below. The optimization is only for September initialization; October rebalance uses sequential report signals.'
];notes.forEach((x,i)=>{v(`B${61+i}`,x);b.getRange(`B${61+i}:P${61+i}`).merge();b.getRange(`B${61+i}:P${61+i}`).format.wrapText=true;b.getRange(`B${61+i}:P${61+i}`).format.rowHeight=30;});
b.getRange('B70:G70').values=[['Stage','Annual return','Annual risk','Sharpe (4% rf)','Active floors','Active caps']];d.stages.forEach((x,i)=>b.getRange(`B${71+i}:G${71+i}`).values=[[x.stage,x.expected_return,x.risk,x.sharpe,x.floors,x.caps]]);b.getRange('C71:D73').setNumberFormat('0.00%');b.getRange('E71:E73').setNumberFormat('0.0000');
w.recalculate();
const original=b.getRange('J6').values[0][0],mean=b.getRange('K6').values[0][0],starting=s.getRange('C7').values[0][0];
v('J6',original+.001);w.recalculate();
if(Math.abs(b.getRange('K6').values[0][0]-mean-.00025)>1e-10)throw Error('Group 4 not included');
if(s.getRange('C7').values[0][0]===starting)throw Error('Consensus did not reach report');
v('J6',original);w.recalculate();
await (await SpreadsheetFile.exportXlsx(w)).save(output);
for(const range of ['B2:P12','B48:P68']){const png=await w.render({sheetName:'Corrected basis',range,scale:1});await fs.writeFile(`${output}.${range.replace(':','-')}.png`,new Uint8Array(await png.arrayBuffer()));}
console.log((await w.inspect({kind:'region',sheetId:b.name,range:'B48:C58',maxChars:1600})).ndjson);
