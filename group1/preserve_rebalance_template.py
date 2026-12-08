"""Apply artifact-authored holdings and formula caches without rewriting the template."""
import argparse
import copy
import json
import zipfile
from pathlib import Path
from lxml import etree as ET
import openpyxl

NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
Q=lambda name:'{'+NS+'}'+name

def preserve(source, calculated, destination):
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(calculated) as calc:
        parts={name:src.read(name) for name in src.namelist()}
        styles=ET.fromstring(parts['xl/styles.xml'])
        fills=styles.find(Q('fills')); xfs=styles.find(Q('cellXfs'))
        fill_id=len(fills)
        fill=ET.SubElement(fills,Q('fill'))
        pattern=ET.SubElement(fill,Q('patternFill'),patternType='solid')
        ET.SubElement(pattern,Q('fgColor'),rgb='FFFFF2CC')
        ET.SubElement(pattern,Q('bgColor'),indexed='64')
        fills.set('count',str(len(fills)))
        highlights={}; changes=[]
        for name in ['xl/worksheets/sheet1.xml','xl/worksheets/sheet2.xml']:
            root=ET.fromstring(parts[name]); updated=ET.fromstring(calc.read(name))
            cells={c.get('r'):c for c in updated.iter(Q('c'))}
            for c in root.iter(Q('c')):
                address=c.get('r'); other=cells.get(address)
                if other is None:continue
                target=name.endswith('sheet2.xml') and address in {f'C{r}' for r in range(61,101)}
                formula=c.find(Q('f')) is not None
                if not (target or formula):continue
                if target:
                    old=float(c.find(Q('v')).text); new=float(other.find(Q('v')).text)
                    if abs(old-new)<=1e-9:
                        continue
                    if abs(old-new)>1e-9:
                        style=int(c.get('s','0'))
                        if style not in highlights:
                            xf=copy.deepcopy(xfs[style]);xf.set('fillId',str(fill_id));xf.set('applyFill','1')
                            highlights[style]=len(xfs);xfs.append(xf)
                        c.set('s',str(highlights[style]));changes.append(address)
                        # Corrected starting holdings can be linked formulas;
                        # a changed holding must become the new input value.
                        prior_formula=c.find(Q('f'))
                        if prior_formula is not None:c.remove(prior_formula)
                # Preserve original formulas and replace only their calculated results.
                for child in list(c):
                    if child.tag in {Q('v'),Q('is')}:c.remove(child)
                for child in other:
                    if child.tag in {Q('v'),Q('is')}:c.append(copy.deepcopy(child))
                if other.get('t') is None:c.attrib.pop('t',None)
                else:c.set('t',other.get('t'))
            parts[name]=ET.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
        xfs.set('count',str(len(xfs)))
        parts['xl/styles.xml']=ET.tostring(styles,xml_declaration=True,encoding='UTF-8',standalone=True)
        destination.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as out:
            for name,data in parts.items():out.writestr(name,data)
    a=openpyxl.load_workbook(source);b=openpyxl.load_workbook(destination)
    assert a.sheetnames==b.sheetnames
    count=0
    for sheet in a:
        new=b[sheet.title]
        assert str(sheet.merged_cells)==str(new.merged_cells)
        for row in sheet:
            for cell in row:
                target=sheet.title=='PTF Efficiency Report' and cell.coordinate in changes
                nc=new[cell.coordinate]
                if target:
                    assert nc.fill.fgColor.rgb=='FFFFF2CC';count+=1
                    assert cell.number_format==nc.number_format
                else:
                    assert cell.value==nc.value,(sheet.title,cell.coordinate,cell.value,nc.value)
                    assert cell._style==nc._style,(sheet.title,cell.coordinate,'style')
    cached=openpyxl.load_workbook(destination,data_only=True)
    errors=[(s.title,c.coordinate,c.value) for s in cached for row in s for c in row if c.data_type=='e']
    assert not errors,errors
    print(json.dumps({'changed_holdings':count,'formula_errors':errors,'efficiency':cached['PTF Efficiency Report']['I2'].value,'output':str(destination)},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('calculated',type=Path);p.add_argument('destination',type=Path)
    args=p.parse_args();preserve(args.source,args.calculated,args.destination)
