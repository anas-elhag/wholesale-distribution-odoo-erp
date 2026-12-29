"""Deterministic migration preflight for the simulated source data (standard library)."""
import csv, json, argparse, re
from pathlib import Path
from decimal import Decimal
BASE=Path(__file__).resolve().parent

def read(p):
    with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def write(p, rows):
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def normalize(rows,key,fields):
    found={};issues=[]
    for i,r in enumerate(rows,2):
        n={k:v.strip() for k,v in r.items()};n[key]=n[key].upper()
        for k,fn in fields.items():n[k]=fn(n[k])
        if not n[key] or not n['name']: raise ValueError(f'Missing key/name at source row {i}')
        if n[key] in found:
            if found[n[key]]!=n: raise ValueError(f'Conflicting duplicate {n[key]} at row {i}')
            issues.append({'row':i,'key':n[key],'action':'Identical normalized duplicate removed'})
        else: found[n[key]]=n
    return list(found.values()),issues

def process():
    vr=read(BASE/'raw/vendors.csv');pr=read(BASE/'raw/products.csv')
    vendors,vi=normalize(vr,'vendor_ref',{'email':str.lower,'lead_days':lambda x:str(int(x))})
    products,pi=normalize(pr,'sku',{'vendor_ref':str.upper,**{k:lambda x:format(Decimal(x).normalize(),'f') for k in ['unit_cost','sale_price','opening_qty','min_qty','max_qty']}})
    known={v['vendor_ref'] for v in vendors}
    for v in vendors:
        assert v['email'].endswith('.example') and int(v['lead_days'])>=0
    for p in products:
        assert p['vendor_ref'] in known and all(Decimal(p[k])>=0 for k in ['unit_cost','sale_price','opening_qty','min_qty','max_qty'])
        assert Decimal(p['min_qty'])<=Decimal(p['max_qty'])
    assert len(vendors)==3 and len(products)==10
    return vendors,products,{'raw_vendor_rows':len(vr),'clean_vendor_rows':len(vendors),'raw_product_rows':len(pr),'clean_product_rows':len(products),'issues':vi+pi,'result':'PASS: normalized source keys and vendor references validated'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--write',action='store_true');args=parser.parse_args()
    v,p,report=process()
    if args.write:
        write(BASE/'cleaned/vendors.csv',v);write(BASE/'cleaned/products.csv',p)
    else:
        assert v==read(BASE/'cleaned/vendors.csv') and p==read(BASE/'cleaned/products.csv'),'Packaged clean CSV differs from source normalization'
    expected_v=[{'id':'__import__.wd_'+x['vendor_ref'].lower(),'name':x['name'],'ref':x['vendor_ref'],'email':x['email'],'is_company':'True'} for x in v]
    expected_p=[{'id':'__import__.wd_'+x['sku'].lower().replace('-','_'),'name':x['name'],'default_code':x['sku'],'list_price':x['sale_price'],'standard_price':x['unit_cost']} for x in p]
    index={x['vendor_ref']:x for x in v}
    expected_s=[{'id':'__import__.wd_si_'+x['sku'].lower().replace('-','_'),'partner_id/id':'__import__.wd_'+x['vendor_ref'].lower(),'product_tmpl_id/id':'__import__.wd_'+x['sku'].lower().replace('-','_'),'price':x['unit_cost'],'delay':index[x['vendor_ref']]['lead_days'],'min_qty':'1'} for x in p]
    for name,records in [('vendors',expected_v),('products',expected_p),('vendor_pricelists',expected_s)]:
        path=BASE/'import'/f'{name}.csv'
        if args.write: write(path,records)
        else: assert read(path)==records, f'Import mapping mismatch: {name}'
    report['native_import_file_rows']={ 'vendors':len(expected_v),'products':len(expected_p),'supplier_prices':len(expected_s)}
    print(json.dumps(report,indent=2))
