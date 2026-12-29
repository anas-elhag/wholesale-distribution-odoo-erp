"""Read-only independent verification of the installed database."""
import json, csv
from pathlib import Path
from datetime import datetime, timezone
from odoo import release
assert env.cr.dbname=='wholesale_demo'
assert env['ir.config_parameter'].sudo().get_param('wd_reference.seeded'), 'Seed not committed'
with Path('/project/reports/expected_stock_reconciliation.csv').open(newline='') as f: expected=list(csv.DictReader(f))
warehouse=env['stock.warehouse'].search([('company_id','=',env.company.id)],limit=1)
rows=[]
for e in expected:
 p=env['product.product'].search([('default_code','=',e['sku'])]); assert len(p)==1
 actual=p.with_context(location=warehouse.lot_stock_id.id).qty_available
 rows.append({'sku':e['sku'],'expected':float(e['expected_closing']),'actual':actual,'difference':actual-float(e['expected_closing'])})
pos=env['purchase.order'].search([])
bills=pos.invoice_ids
checks={'stock_matches':all(abs(r['difference'])<1e-6 for r in rows),'all_po_confirmed':bool(pos) and all(p.state=='purchase' for p in pos),'all_receipts_done':bool(pos.picking_ids) and all(p.state=='done' for p in pos.picking_ids),'one_bill_per_po':all(len(p.invoice_ids)==1 for p in pos),'bills_posted_and_zero_residual':bool(bills) and all(b.state=='posted' and abs(b.amount_residual)<1e-6 for b in bills),'total_usd':abs(sum(pos.mapped('amount_total'))-12276)<1e-6,'rules_retained':env['stock.warehouse.orderpoint'].search_count([('product_id.default_code','in',['LAP-001','KEY-001','MOU-001'])])==3,'purchase_quantities':{l.product_id.default_code:l.product_qty for l in pos.order_line}=={'LAP-001':17,'KEY-001':45,'MOU-001':52}}
print('WD_REPORT_JSON='+json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),'odoo_version':release.version,'checks':checks,'stock':rows,'status':'PASS' if all(checks.values()) else 'FAIL'},default=str))
