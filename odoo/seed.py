"""Run in Odoo 19 shell on the dedicated, empty wholesale_demo database."""
import csv
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from odoo import Command, fields, release

ROOT = Path('/project')
DB = 'wholesale_demo'
MARK = 'wd_reference.seeded'
assert env.cr.dbname == DB, 'Refusing to seed any other database'
assert not env['ir.config_parameter'].sudo().get_param(MARK), 'Already seeded. Use verify or an isolated reset.'
assert not env['purchase.order'].search_count([]), 'Requires an empty demo database.'
admin = env.ref('base.user_admin')
assert admin.id != 1, 'Permanent manual rules must use a regular administrator, not the superuser'
E = env(user=admin.id, su=True, context={**env.context, 'lang':'en_US', 'tracking_disable':True, 'mail_create_nosubscribe':True})
company = E.company
company.write({'name':'Wholesale Distribution Demo'})
if company.currency_id.name != 'USD':
    raise RuntimeError('This reference assumes a fresh USD company. Do not change currency after posting entries.')
if not E['account.journal'].search_count([('company_id','=',company.id),('type','=','purchase')]):
    E['account.chart.template'].try_loading('us', company=company, install_demo=False)
warehouse = E['stock.warehouse'].search([('company_id','=',company.id)], limit=1)
assert warehouse, 'No warehouse found'
warehouse.name = 'Main Warehouse'
warehouse.write({'reception_steps':'one_step','delivery_steps':'ship_only'})
warehouse.in_type_id.create_backorder = 'always'
location = warehouse.lot_stock_id
buy = E.ref('purchase_stock.route_warehouse0_buy')
admin.sudo().write({'password':os.environ['WD_ADMIN_PASSWORD']})
results=[]
snapshots=[]

def read_csv(path):
    with (ROOT/path).open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))

def check(tid, condition, actual, expected):
    results.append({'id':tid,'status':'PASS' if condition else 'FAIL','actual':actual,'expected':expected})
    if not condition:
        raise AssertionError(f'{tid}: {actual!r}; expected {expected!r}')

def load(model, path):
    with (ROOT/path).open(newline='',encoding='utf-8') as f:
        rows=list(csv.reader(f))
    res=E[model].load(rows[0],rows[1:])
    if not res.get('ids') or any(m.get('type')=='error' for m in res.get('messages',[])):
        raise RuntimeError(f'{model} import failed: {res}')
    return res

def product(sku):
    return E.ref('__import__.wd_'+sku.lower().replace('-','_')).product_variant_id

def qty(p):
    return p.with_context(location=location.id).qty_available

def forecast(p):
    return p.with_context(location=location.id).virtual_available

def same(a,b): return abs(float(a)-float(b))<0.00001

def snap(stage, records):
    E.flush_all(); E.invalidate_all()
    for p in records:
        snapshots.append({'stage':stage,'sku':p.default_code,'on_hand':qty(p),'forecast':forecast(p),
          'reserved':sum(E['stock.quant'].search([('product_id','=',p.id),('location_id','=',location.id)]).mapped('reserved_quantity'))})

vendors=read_csv('data/cleaned/vendors.csv'); rows=read_csv('data/cleaned/products.csv')
# Native import engine, same model.load path used by Odoo's import UI.
v=load('res.partner','data/import/vendors.csv')
p=load('product.template','data/import/products.csv')
category=E['product.category'].create({'name':'Wholesale Electronics','property_cost_method':'standard'})
for row in rows:
    t=product(row['sku']).product_tmpl_id
    t.write({'type':'consu','is_storable':True,'purchase_ok':True,'sale_ok':True,
        'categ_id':category.id,'purchase_method':'receive','route_ids':[Command.set(buy.ids)],
        'taxes_id':[Command.clear()],'supplier_taxes_id':[Command.clear()]})
si=load('product.supplierinfo','data/import/vendor_pricelists.csv')
for row in rows:
    t=product(row['sku']).product_tmpl_id
    t.seller_ids.write({'currency_id':company.currency_id.id,'company_id':company.id})
    # Inventory adjustment creates actual opening stock movements, not a direct quantity write.
    quant=E['stock.quant'].with_context(inventory_mode=True).create({'product_id':t.product_variant_id.id,'location_id':location.id,'inventory_quantity':float(row['opening_qty'])})
    action=quant.with_context(inventory_mode=True).action_apply_inventory()
    if isinstance(action,dict): raise RuntimeError(f'Unexpected inventory adjustment wizard: {action}')
all_products=E['product.product'].browse([product(r['sku']).id for r in rows])
check('TC-P01',len(v['ids'])==3 and len(p['ids'])==10 and len(si['ids'])==10 and all(
    same(qty(product(r['sku'])),r['opening_qty']) and product(r['sku']).name==r['name'] and
    same(product(r['sku']).standard_price,r['unit_cost']) and same(product(r['sku']).list_price,r['sale_price']) and
    product(r['sku']).seller_ids.partner_id.ref==r['vendor_ref'] for r in rows),
    {'vendor_count':len(v['ids']),'product_count':len(p['ids']),'pricelist_count':len(si['ids'])},'3 vendors, 10 products, 10 linked pricelists and matching opening quantities')
# Negative import data test: raw key duplicates; cleaned files must contain unique normalized keys and valid references.
raw=read_csv('data/raw/products.csv'); keys=[r['sku'].strip().upper() for r in raw]
raw_v=read_csv('data/raw/vendors.csv'); vk=[r['vendor_ref'].strip().upper() for r in raw_v]
check('TC-P02',len(keys)>len(set(keys)) and len(vk)>len(set(vk)) and len({r['sku'] for r in rows})==10 and all(r['vendor_ref'] in {x['vendor_ref'] for x in vendors} for r in rows),{'raw_products':len(raw),'raw_vendors':len(raw_v),'clean_products':len(rows),'clean_vendors':len(vendors)},'Duplicates detected and corrected; all references valid')
snap('opening',all_products)
rules=E['stock.warehouse.orderpoint']
for row in rows:
    if float(row['max_qty']):
        pp=product(row['sku'])
        rules |= E['stock.warehouse.orderpoint'].create({'product_id':pp.id,'location_id':location.id,'warehouse_id':warehouse.id,
            'company_id':company.id,'trigger':'manual','route_id':buy.id,'product_min_qty':float(row['min_qty']),'product_max_qty':float(row['max_qty'])})
E.flush_all(); E.invalidate_all()
rules._compute_qty_to_order_computed()
initial={r.product_id.default_code:float(r.qty_to_order) for r in rules}
check('TC-P03',initial=={'LAP-001':17.0,'KEY-001':45.0,'MOU-001':52.0},initial,'17, 45 and 52 units respectively')
# Generate RFQs using the native replenishment action, not fabricated PO data.
rules.action_replenish()
orders=E['purchase.order'].search([('state','in',['draft','sent'])])
rfq={l.product_id.default_code:float(l.product_qty) for l in orders.order_line if l.product_id}
check('TC-P03-RFQ',rfq==initial,rfq,initial)
rfq_refs=[{'number':o.name,'vendor':o.partner_id.name,'state':o.state,'total':o.amount_total} for o in orders]
orders.button_confirm()
check('TC-P04-PO',all(o.state=='purchase' for o in orders),orders.mapped('state'),'All POs confirmed')
snap('confirmed_po',all_products)
E.flush_all(); E.invalidate_all()
# Re-browse by product; no second RFQ should be necessary after confirmed receipts are planned.
rules=E['stock.warehouse.orderpoint'].search([('product_id','in',all_products.ids),('location_id','=',location.id)])
rules._compute_qty_to_order_computed()
need={r.product_id.default_code:float(r.qty_to_order) for r in rules}
check('TC-P04',len(rules)==3 and all(same(x,0) for x in need.values()),need,'All three rules retained; no additional replenishment needed')

def receive(picking, partial=None):
    picking.action_assign()
    for move in picking.move_ids.filtered(lambda m:m.state not in ('done','cancel')):
        target=(partial or {}).get(move.product_id.default_code,move.product_uom_qty)
        move.quantity=target
        move.picked=True
    picking.button_validate()
    if picking.state!='done': raise RuntimeError(f'Receipt/delivery not completed: {picking.name}')
    return picking

# Partial receipt on laptop: 12 of 17, then backorder of 5.
lap_po=orders.filtered(lambda o: 'LAP-001' in o.order_line.product_id.mapped('default_code'))
assert len(lap_po)==1
lap_line=lap_po.order_line.filtered(lambda l:l.product_id.default_code=='LAP-001')
check('TC-P08-PRE',same(lap_line.qty_to_invoice,0),lap_line.qty_to_invoice,'0 before receipt (received-quantity billing)')
first=receive(lap_po.picking_ids.filtered(lambda x:x.state not in ('done','cancel')),{'LAP-001':12})
back=E['stock.picking'].search([('backorder_id','=',first.id),('state','not in',['done','cancel'])])
check('TC-P08',len(back)==1 and same(sum(back.move_ids.mapped('product_uom_qty')),5) and same(lap_line.qty_to_invoice,12) and same(qty(product('LAP-001')),15),
      {'first_receipt':first.name,'backorder':back.mapped('name'),'billable_qty':lap_line.qty_to_invoice,'on_hand':qty(product('LAP-001'))},'12 received / 5 open; 12 billable; stock 15')
snap('partial_laptop_receipt',all_products)
receive(back)
for po in orders-lap_po:
    for pick in po.picking_ids.filtered(lambda x:x.state not in ('done','cancel')): receive(pick)
check('TC-P05',all(same(qty(product(sku)),n) for sku,n in {'LAP-001':20,'KEY-001':50,'MOU-001':60}.items()),{s:qty(product(s)) for s in initial},'20, 50, 60 on hand')
snap('main_receipts_complete',all_products)
# Use a simulated cash journal with a real ledger counterpart. No external bank connection.
cash=E['account.journal'].search([('company_id','=',company.id),('type','=','cash')],limit=1)
if not cash:
    cash=E['account.journal'].create({'name':'Simulation Cash','code':'SIMC','type':'cash','company_id':company.id})
assert cash.default_account_id, 'Cash journal must have a liquidity account'
method=cash.outbound_payment_method_line_ids.filtered(lambda m:m.payment_method_id.code=='manual')[:1]
assert method,'No manual outbound payment method in cash journal'
# Direct cash posting; not a claim of bank statement reconciliation.
method.payment_account_id=cash.default_account_id

def bill_pay(po):
    po.action_create_invoice()
    bill=po.invoice_ids.filtered(lambda b:b.state=='draft')
    assert len(bill)==1, f'Expected one draft vendor bill for {po.name}'
    bill.write({'invoice_date':fields.Date.today(),'ref':'SIM-'+po.name})
    bill.action_post()
    assert same(bill.amount_total,po.amount_total), f'Mismatch for {po.name}'
    wizard=E['account.payment.register'].with_context(active_model='account.move',active_ids=bill.ids).create({'journal_id':cash.id,'payment_method_line_id':method.id,'payment_date':fields.Date.today()})
    payments=wizard._create_payments()
    E.flush_all(); E.invalidate_all()
    check('TC-P06-'+po.name,bool(payments) and same(bill.amount_residual,0),{'bill':bill.name,'total':bill.amount_total,'residual':bill.amount_residual,'payment_state':bill.payment_state,'payments':payments.mapped('name')},'Posted vendor bill, linked cash payment, zero residual')
    return bill
for po in orders: bill_pay(po)
snap('final',all_products)
E.flush_all(); E.invalidate_all()
rules=E['stock.warehouse.orderpoint'].search([('product_id','in',all_products.ids),('location_id','=',location.id)])
rules._compute_qty_to_order_computed()
check('TC-P09',len(rules)==3 and all(same(r.qty_to_order,0) for r in rules),{r.product_id.default_code:r.qty_to_order for r in rules},'All three replenishment rules satisfied')
# Independently reconcile actual done stock moves into/out of main warehouse.
recon=[]
for row in rows:
    pp=product(row['sku']); incoming=E['stock.move'].search([('product_id','=',pp.id),('state','=','done'),('location_dest_id','=',location.id)])
    outgoing=E['stock.move'].search([('product_id','=',pp.id),('state','=','done'),('location_id','=',location.id)])
    opening=sum(incoming.filtered(lambda m:m.location_id.usage=='inventory').mapped('quantity'))
    receipts=sum(incoming.filtered(lambda m:m.location_id.usage=='supplier').mapped('quantity'))
    deliveries=sum(outgoing.filtered(lambda m:m.location_dest_id.usage=='customer').mapped('quantity'))
    other=sum(incoming.mapped('quantity'))-opening-receipts-sum(outgoing.mapped('quantity'))+deliveries
    balance=opening+receipts-deliveries+other
    recon.append({'sku':row['sku'],'opening':opening,'receipts':receipts,'deliveries':deliveries,'other_net':other,'calculated':balance,'actual':qty(pp),'difference':qty(pp)-balance})
check('TC-P07',all(same(x['difference'],0) and same(x['opening'],next(r['opening_qty'] for r in rows if r['sku']==x['sku'])) for x in recon),recon,'Every SKU reconciles to actual quants and agreed opening count')
expected=read_csv('reports/expected_stock_reconciliation.csv')
check('TC-P07-PLAN',all(same(x['actual'],next(r['expected_closing'] for r in expected if r['sku']==x['sku'])) for x in recon),{x['sku']:x['actual'] for x in recon},'Closing quantities match acceptance baseline')
check('TC-P06-TOTAL',same(sum(orders.mapped('amount_total')),12276),sum(orders.mapped('amount_total')),'USD 12,276 total purchases')
E['ir.config_parameter'].sudo().set_param(MARK,datetime.now(timezone.utc).isoformat())
report={'database':DB,'odoo_version':release.version,'timestamp':datetime.now(timezone.utc).isoformat(),'status':'PASS','tests':results,'rfq_snapshot':rfq_refs,'stock_snapshots':snapshots,'reconciliation':recon,'purchase_orders':[{'id':o.id,'number':o.name,'vendor':o.partner_id.name,'total':o.amount_total,'state':o.state,'receipt_refs':o.picking_ids.mapped('name'),'bills':[{'id':b.id,'name':b.name,'total':b.amount_total,'residual':b.amount_residual,'payment_state':b.payment_state} for b in o.invoice_ids]} for o in orders], 'products':[{'id':x.id,'sku':x.default_code,'name':x.name,'qty_available':qty(x),'cost':x.standard_price,'vendor':x.seller_ids.partner_id.name} for x in all_products]}
E.cr.commit()
print('WD_REPORT_JSON='+json.dumps(report,default=str,ensure_ascii=False))
