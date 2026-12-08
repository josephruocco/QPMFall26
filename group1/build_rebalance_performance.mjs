import fs from 'node:fs/promises';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const [input,output]=process.argv.slice(2);
const d=JSON.parse(await fs.readFile(input,'utf8'));
const wb=Workbook.create();
const names=['Summary','Weekly performance','Trades','Initial holdings','Prices','Inputs','Signal log'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
const col=n=>{let t='';while(n){n--;t=String.fromCharCode(65+n%26)+t;n=Math.floor(n/26);}return t;};
const v=(s,a,x)=>s.getRange(a).values=[[x]];
const f=(s,a,x)=>{
 if(x.includes('/')&&((s.name==='Summary')||(s.name==='Weekly performance'&&/^[HIJKL]/.test(a))||(s.name==='Trades'&&a.startsWith('P'))))x=`=IFERROR(${x.slice(1)},"n.a.")`;
 s.getRange(a).formulas=[[x]];s.getRange(a).format.font.color=x.includes('!')?'#008000':'#000000';
};
const date=x=>(Date.parse(x+'T00:00:00Z')-Date.UTC(1899,11,30))/86400000;
const money='#,##0.00;(#,##0.00);0.00';
const pct='0.00%;(0.00%);0.00%';
function setup(s,title,end,last){
 s.showGridLines=false;s.getRange(`A1:${end}${last}`).format.font={name:'Helvetica Neue',size:10};
 s.getRange(`A1:${end}${last}`).format.verticalAlignment='center';
 s.getRange(`B5:${end}${last}`).format.rowHeight=14;
 s.getRange(`B1:${end}${last}`).format.columnWidth=17;
 s.getRange(`A1:A${last}`).format.columnWidth=2.83203125;
 v(s,'B2',title);s.getRange('B2').format.font.size=14;s.getRange('B2').format.font.bold=true;
 s.getRange(`B2:${end}2`).format.borders={bottom:{style:'thin',color:'#D9D9D9'}};
 s.getRange(`C6:${end}${last}`).format.horizontalAlignment='right';
}
function header(s,row,labels){s.getRange(`B${row}:${col(labels.length+1)}${row}`).values=[labels];let r=s.getRange(`B${row}:${col(labels.length+1)}${row}`);r.format.fill='#F2F2F2';r.format.font.bold=true;r.format.wrapText=true;r.format.horizontalAlignment='center';r.format.rowHeight=30;}
for(const n of names)setup(sheets[n],n,n==='Prices'?'AQ':n==='Trades'?'V':n==='Initial holdings'?'M':'L',n==='Signal log'?d.signal_log.length+5:n==='Inputs'?80:n==='Trades'?62:60);
const inp=sheets.Inputs;
v(inp,'B5','Initial capital');v(inp,'C5',d.capital);
v(inp,'B6','Trading cost');v(inp,'C6',d.fee_rate);
v(inp,'B7','Initial cash');v(inp,'C7',d.initial_cash);
v(inp,'B8','Rebalance date');v(inp,'C8',date('2026-10-21'));inp.getRange('C8').setNumberFormat('mmm d, yyyy');
v(inp,'B9','Cash interest');v(inp,'C9',0);
v(inp,'B10','Initial after-fee NAV');f(inp,'C10','=C5/(1+C6*SUM(G12:G51))');inp.getRange('C10').setNumberFormat(money);
header(inp,11,['Ticker','Adjusted units','Initial Adj Close','Oct 21 consensus','Report target','Sep 4 consensus']);
for(let i=0;i<40;i++){const r=12+i;inp.getRange(`B${r}:G${r}`).values=[[d.tickers[i],null,d.initial_prices[i],d.consensus_weights[i],d.target_weights[i],d.september_weights[i]]];f(inp,`C${r}`,`=$C$10*G${r}/D${r}`);}
f(inp,'C7','=C10*(1-SUM(G12:G51))');
inp.getRange('C5:C7').setNumberFormat(money);inp.getRange('C6').setNumberFormat(pct);inp.getRange('C9').setNumberFormat(pct);
inp.getRange('C12:C51').setNumberFormat('#,##0.0000');inp.getRange('D12:D51').setNumberFormat(money);inp.getRange('E12:G51').setNumberFormat('0.000%');
inp.getRange('C5:C9').format.font.color='#0000FF';inp.getRange('C12:F51').format.font.color='#0000FF';
v(inp,'B54','Sources and calculation basis');inp.getRange('B54').format.font.bold=true;
const sources=d.notes;
sources.forEach((text,i)=>{v(inp,`B${55+i}`,text);inp.getRange(`B${55+i}:L${55+i}`).merge();inp.getRange(`B${55+i}:L${55+i}`).format.wrapText=true;inp.getRange(`B${55+i}:L${55+i}`).format.rowHeight=30;});
const p=sheets.Prices,dates=[...d.pre_dates,...d.post_dates];
header(p,5,['Date',...d.tickers,'SPY adjusted']);
dates.forEach((dt,i)=>{let r=6+i;v(p,`B${r}`,date(dt));p.getRange(`C${r}:AP${r}`).values=[i<8?d.pre_prices[i]:d.post_prices[i-8]];v(p,`AQ${r}`,d.spy_adjusted[i]);});
p.getRange('B6:B18').setNumberFormat('mmm d, yyyy');p.getRange('C6:AQ18').setNumberFormat('0.0000');
v(p,'B21','October 21 raw closing prices for trade calculations');p.getRange('C23:AP23').values=[d.rebalance_prices];v(p,'B23',date('2026-10-21'));p.getRange('B23').setNumberFormat('mmm d, yyyy');
v(p,'B25','Rows 6–18 are adjusted closes. Row 23 is raw Close for share execution only.');
p.getRange('C23:AP23').setNumberFormat('0.0000');
const init=sheets['Initial holdings'];
header(init,5,['Ticker','Adjusted units','Initial Adj Close','Starting value',...d.pre_dates]);
init.getRange('F5:M5').values=[d.pre_dates.map(date)];init.getRange('F5:M5').setNumberFormat('mmm d');
for(let i=0;i<40;i++){let r=6+i,ir=12+i;f(init,`B${r}`,`=Inputs!B${ir}`);f(init,`C${r}`,`=Inputs!C${ir}`);f(init,`D${r}`,`=Inputs!D${ir}`);f(init,`E${r}`,`=C${r}*D${r}`);for(let j=0;j<8;j++)f(init,`${col(6+j)}${r}`,`=$C${r}*Prices!${col(3+i)}${6+j}`);}
v(init,'B47','Equity value');v(init,'B48','Cash');v(init,'B49','Portfolio value');v(init,'B51','Initial trading costs');f(init,'E51','=Inputs!C5-Inputs!C10');
for(let j=0;j<8;j++){let c=col(6+j);f(init,`${c}47`,`=SUM(${c}6:${c}45)`);f(init,`${c}48`,'=Inputs!C7');f(init,`${c}49`,`=SUM(${c}47:${c}48)`);}
f(init,'E47','=SUM(E6:E45)');
init.getRange('D6:M51').setNumberFormat(money);init.getRange('C6:C45').setNumberFormat('#,##0.0000');
const t=sheets.Trades;
header(t,5,['Ticker','Consensus weight','Target weight','Oct 21 price','Opening allocation','Opening shares','Opening value','Target allocation','Final shares','Share change','Buy value','Sell value','Trading fee','Final value','Actual weight','Weight difference']);
for(let i=0;i<40;i++){let r=6+i,ir=12+i;
 const formulas={B:`=Inputs!B${ir}`,C:`=Inputs!E${ir}`,D:`=Inputs!F${ir}`,E:`=Prices!${col(3+i)}23`,F:`=$C$48*C${r}`,G:`=ROUNDDOWN(F${r}/E${r}+0.00000001,0)`,H:`=G${r}*E${r}`,I:`=$C$48*D${r}`,J:`=G${r}-S${r}+V${r}`,K:`=J${r}-G${r}`,L:`=MAX(K${r},0)*E${r}`,M:`=MAX(-K${r},0)*E${r}`,N:`=(L${r}+M${r})*Inputs!$C$6`,O:`=J${r}*E${r}`,P:`=O${r}/$C$52`,Q:`=P${r}-D${r}`,S:`=IF(D${r}<C${r}-0.000000001,MIN(G${r},ROUNDUP($C$48*(C${r}-D${r})/E${r}-0.00000001,0)),0)`,T:`=S${r}*E${r}`,U:`=MAX(D${r}-C${r},0)*$C$48`,V:`=MIN(ROUNDDOWN(U${r}*$C$50/E${r}+0.00000001,0),MAX(0,ROUNDDOWN(0.1*$C$56/E${r}+0.00000001,0)-G${r}+S${r}))`};for(const [c,x]of Object.entries(formulas))f(t,`${c}${r}`,x);
}
v(t,'B46','Totals');for(const c of ['C','D','F','G','H','I','J','K','L','M','N','O','P','Q'])f(t,`${c}46`,`=SUM(${c}6:${c}45)`);
for(const c of ['S','T','U','V'])f(t,`${c}46`,`=SUM(${c}6:${c}45)`);
t.getRange('S5:V5').values=[['Shares sold','Sale proceeds','Desired buys','Shares bought']];t.getRange('S5:V5').format.wrapText=true;
const controls=[['October 21 portfolio value',"='Initial holdings'!M49"],['Consensus opening cash','=C48-H46'],['Purchase funding scale','=IF(U46=0,1,IFERROR(MIN(1,T46*(1-Inputs!C6)/((1+Inputs!C6)*U46)),"n.a."))'],['Actual fees','=N46'],['After-fee portfolio value','=C48-C51'],['Final cash','=C52-O46'],['Cash plus equity check','=C53+O46-C52'],['Cash-flow check','=C49+M46-L46-C51-C53'],['Conservative after-fee NAV','=C48-Inputs!C6*(T46+U46)']];
controls.forEach(([label,formula],i)=>{v(t,`B${48+i}`,label);f(t,`C${48+i}`,formula);});
t.getRange('B48:B55').format.columnWidth=27;
t.getRange('C6:D46').setNumberFormat('0.000%');t.getRange('E6:O46').setNumberFormat(money);for(const c of ['G','J','K'])t.getRange(`${c}6:${c}46`).setNumberFormat('#,##0;(#,##0);0');t.getRange('P6:Q46').setNumberFormat('0.000%');t.getRange('C48:C56').setNumberFormat(money);t.getRange('C50').setNumberFormat('0.0000%');
const wk=sheets['Weekly performance'];
header(wk,5,['Date','Phase','Equity total-return value','Cash','Extra dividends (none)','Portfolio value','Period return','Period cumulative','SPY index','SPY period return','SPY cumulative']);
dates.forEach((dt,i)=>{let r=6+i;f(wk,`B${r}`,`=Prices!B${r}`);v(wk,`C${r}`,i<8?'Before rebalance':'After rebalance');
 if(i<8){f(wk,`D${r}`,`='Initial holdings'!${col(6+i)}47`);f(wk,`E${r}`,'=Inputs!C7');v(wk,`F${r}`,0);}else{
  // Each term pairs one fixed share count with its matching price or dividend.
  f(wk,`D${r}`,'='+d.tickers.map((_,k)=>`Trades!O${6+k}*Prices!${col(3+k)}${r}/Prices!${col(3+k)}$13`).join('+'));
  f(wk,`E${r}`,'=Trades!C53');
  v(wk,`F${r}`,0);
 }
 f(wk,`G${r}`,`=SUM(D${r}:F${r})`);f(wk,`H${r}`,i===0?'=G6/Inputs!C5-1':`=G${r}/G${r-1}-1`);f(wk,`I${r}`,`=G${r}/Inputs!$C$5-1`);
 f(wk,`J${r}`,`=Prices!AQ${r}/Prices!$AQ$6`);f(wk,`K${r}`,i===0?`=J${r}-1`:`=J${r}/J${r-1}-1`);f(wk,`L${r}`,`=J${r}-1`);
});
wk.getRange('B6:B18').setNumberFormat('mmm d, yyyy');wk.getRange('D6:G18').setNumberFormat(money);wk.getRange('H6:I18').setNumberFormat(pct);wk.getRange('J6:J18').setNumberFormat('0.0000');wk.getRange('K6:L18').setNumberFormat(pct);wk.getRange('C5:C18').format.columnWidth=21;
v(wk,'B21','One continuous four-group consensus. September 4 includes initial fees; October 28 includes rebalance fees.');
v(wk,'B23','October 21 after-trade value');f(wk,'E23','=Trades!C52');wk.getRange('E23').setNumberFormat(money);
const sum=sheets.Summary;
header(sum,5,['Measure','Portfolio','SPY']);sum.getRange('B5:B16').format.columnWidth=34;
const rows=[['Sep 4–Oct 21 return',"='Weekly performance'!I13","='Weekly performance'!L13"],['Oct 21–Nov 25 return',"='Weekly performance'!G18/'Weekly performance'!G13-1","='Weekly performance'!J18/'Weekly performance'!J13-1"],['Full-period return',"='Weekly performance'!I18","='Weekly performance'!L18"],['November 25 value',"='Weekly performance'!G18",null],['Rebalance trading costs','=Trades!C51',null],['Cash after rebalance','=Trades!C53',null],['Initial trading costs',"='Initial holdings'!E51",null]];
rows.forEach(([label,a,b],i)=>{let r=6+i;v(sum,`B${r}`,label);if(a)f(sum,`C${r}`,a);if(b)f(sum,`D${r}`,b);});sum.getRange('C6:D8').setNumberFormat(pct);sum.getRange('C9:C12').setNumberFormat(money);
v(sum,'B15','September 4–November 25, 2026. Rebalance at the October 21 close.');
v(sum,'B17','Consensus includes all four groups. Group 1 starts from a corrected 4% risk-free optimization; Groups 2–4 retain supplied initial weights.');
v(sum,'B19','October holdings are carried forward from the corrected September consensus. No switch to a different portfolio or reset of capital.');
v(sum,'B21','Adjusted-close returns throughout; dividends are not double-counted. Rebalance follows current report signals, with whole-share execution and costs.');
for(const r of [15,17,19,21]){sum.getRange(`B${r}:L${r}`).merge();sum.getRange(`B${r}:L${r}`).format.wrapText=true;sum.getRange(`B${r}:L${r}`).format.rowHeight=28;}
header(sum,24,['Date','Portfolio return','SPY return']);
dates.forEach((dt,i)=>{const r=25+i;f(sum,`B${r}`,`=TEXT('Weekly performance'!B${6+i},"mmm d")`);f(sum,`C${r}`,`='Weekly performance'!I${6+i}`);f(sum,`D${r}`,`='Weekly performance'!L${6+i}`);});sum.getRange('C25:D37').setNumberFormat(pct);
const chart=sum.charts.add('line',sum.getRange('B24:D37'));chart.setPosition('F24','M40');chart.title='Sep 4–Nov 25: consensus and SPY';chart.titleTextStyle.fontSize=12;chart.titleTextStyle.typeface='Helvetica Neue';chart.legend={position:'bottom'};chart.xAxis={axisType:'textAxis'};chart.yAxis={numberFormatCode:'0%',numberFormatSourceLinked:false};chart.series.items[0].line={fill:'#233B50',width:2};chart.series.items[1].line={fill:'#336B87',style:'dashed',width:2};
header(sum,42,['Date','Portfolio return','SPY return']);v(sum,'B43','Oct 21');f(sum,'C43','=Trades!C52/Trades!C48-1');v(sum,'D43',0);
for(let i=0;i<5;i++){f(sum,`B${44+i}`,`=TEXT('Weekly performance'!B${14+i},"mmm d")`);f(sum,`C${44+i}`,`='Weekly performance'!G${14+i}/'Weekly performance'!G13-1`);f(sum,`D${44+i}`,`='Weekly performance'!J${14+i}/'Weekly performance'!J13-1`);}sum.getRange('C43:D48').setNumberFormat(pct);
const chart2=sum.charts.add('line',sum.getRange('B42:D48'));chart2.setPosition('F42','M58');chart2.title='Oct 21–Nov 25: rebalance and SPY';chart2.titleTextStyle.fontSize=12;chart2.titleTextStyle.typeface='Helvetica Neue';chart2.yAxis={numberFormatCode:'0%',numberFormatSourceLinked:false};chart2.xAxis.majorGridlines=null;chart2.yAxis.majorGridlines={width:1,fill:'#F2F2F2',style:'solid'};
const log=sheets['Signal log'];header(log,5,['Step','Sell','Buy','Weight transfer','Sell signal','Buy signal','Sell inefficiency','Buy inefficiency','Efficiency before','Efficiency after']);log.getRange(`B6:K${d.signal_log.length+5}`).values=d.signal_log;log.getRange(`E6:E${d.signal_log.length+5}`).setNumberFormat('0.0000%');log.getRange(`H6:K${d.signal_log.length+5}`).setNumberFormat('0.000000');
chart.xAxis.majorGridlines=null;chart.xAxis.minorGridlines=null;
chart.yAxis.majorGridlines={width:1,fill:'#F2F2F2',style:'solid'};
sum.getRange('B2:M2').format.borders={bottom:{style:'thin',color:'#D9D9D9'}};
sum.getUsedRange().format.font.color='#000000';
wb.recalculate();
function check(s,a,expected){const actual=Number(s.getRange(a).values[0][0]);if(Math.abs(actual-expected)>1e-6)throw Error(`${s.name}!${a}: ${actual} != ${expected}`);}
check(t,'C51',d.controls.fees);check(t,'C53',d.controls.cash);check(t,'C54',0);check(t,'C55',0);
d.controls.pre_values.forEach((x,i)=>check(wk,`G${6+i}`,x));d.controls.post_values.forEach((x,i)=>check(wk,`G${14+i}`,x));
check(sum,'C8',d.controls.end_return);check(sum,'C7',d.controls.post_return);
const old=p.getRange('C18').values[0][0], base=wk.getRange('G18').values[0][0], shares=t.getRange('J6').values[0][0];
v(p,'C18',old+1);wb.recalculate();check(wk,'G18',base+shares*t.getRange('E6').values[0][0]/p.getRange('C13').values[0][0]);v(p,'C18',old);wb.recalculate();check(wk,'G18',base);
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!',options:{useRegex:true,maxResults:20},maxChars:1000});console.log(errors.ndjson);
await fs.mkdir(output,{recursive:true});
for(const [name,range]of [['Summary','B2:M58'],['Weekly performance','B2:L23'],['Trades','B2:Q12'],['Initial holdings','B2:M12'],['Prices','B2:H15'],['Inputs','B2:F19'],['Signal log','B2:K12']]){const png=await wb.render({sheetName:name,range,scale:1,format:'png'});await fs.writeFile(`${output}/${name}.png`,new Uint8Array(await png.arrayBuffer()));}
await (await SpreadsheetFile.exportXlsx(wb)).save(`${output}/Group1_Rebalance_Performance.xlsx`);
console.log(JSON.stringify(d.controls));
