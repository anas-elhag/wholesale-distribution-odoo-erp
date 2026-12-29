#!/usr/bin/env python3
"""Local-only deployment wrapper. Requires Docker Compose v2; no Python dependencies."""
import argparse,csv,json,subprocess,sys,secrets
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'runtime'
BASE=['docker','compose','-p','wholesale-reference-v2','-f',str(ROOT/'docker-compose.yml')]
def run(args, **kwargs): return subprocess.run(BASE+args,cwd=ROOT,check=True,**kwargs)
def shell(file, name):
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob(f'{name}*'):
        if old.is_file(): old.unlink()
    cmd=['run','--rm','-T','odoo','odoo','shell','-d','wholesale_demo','--no-http']
    # File already lives in the read-only /project mount. stdin is a single Python statement.
    proc=subprocess.run(BASE+cmd,cwd=ROOT,input=f"exec(compile(open('/project/odoo/{file}').read(), '/project/odoo/{file}', 'exec'))\n",text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (OUT/f'{name}.log').write_text(proc.stdout,encoding='utf-8')
    marker='WD_REPORT_JSON='
    lines=[line.split(marker,1)[1] for line in proc.stdout.splitlines() if line.startswith(marker)]
    if proc.returncode or not lines:
        raise SystemExit(f'Odoo execution not verified. See runtime/{name}.log. No PASS report was generated.')
    report=json.loads(lines[-1]); (OUT/f'{name}.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    for key in ('tests','reconciliation','stock_snapshots','products','stock','purchase_orders'):
        rows=report.get(key)
        if rows:
            with (OUT/f'{name}_{key}.csv').open('w',newline='',encoding='utf-8') as f:
                writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)));writer.writeheader();writer.writerows(rows)
    print(f'{name}: {report.get("status")}; runtime/{name}.json')
    if report.get('status')!='PASS': raise SystemExit(1)

def init():
    path=ROOT/'.env'
    if not path.exists():
        with path.open('x',encoding='utf-8') as f:
            for k in ('WD_DB_PASSWORD','WD_ADMIN_PASSWORD','WD_MASTER_PASSWORD'):
                f.write(f'{k}={secrets.token_urlsafe(24)}\n')
            f.write('WD_PORT=8069\n')
        print('Local credentials generated in .env (excluded from Git).')
    else:
        print('Existing .env retained.')

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','deploy','verify','start','stop','logs']);a=p.parse_args().action
    if a=='init': init(); return
    if a=='deploy':
        init()
        subprocess.run([sys.executable,str(ROOT/'data/prepare.py')],check=True,cwd=ROOT)
        OUT.mkdir(exist_ok=True)
        run(['pull'])
        with (OUT/'image_digests.jsonl').open('w',encoding='utf-8') as f:
            subprocess.run(['docker','image','inspect','--format','{{json .RepoDigests}}','odoo:19.0','postgres:16'],check=True,stdout=f)
        run(['up','-d','--wait','db'])
        with (OUT/'initialization.log').open('w',encoding='utf-8') as f:
            run(['run','--rm','-T','odoo','odoo','-d','wholesale_demo','-i','purchase_stock,account,stock_account,l10n_us','--without-demo','--stop-after-init','--no-http'],stdout=f,stderr=subprocess.STDOUT)
        shell('seed.py','execution')
        run(['up','-d','odoo'])
        shell('verify.py','verification')
        print('Open http://localhost:8069 (or WD_PORT if overridden). Login: admin; password: WD_ADMIN_PASSWORD in .env.')
    elif a=='verify': shell('verify.py','verification')
    elif a=='start':run(['up','-d'])
    elif a=='stop':run(['stop'])
    else:run(['logs','--tail=100','odoo'])
if __name__=='__main__':main()
