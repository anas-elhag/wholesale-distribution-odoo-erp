"""Offline consistency checks; no Odoo runtime is required."""
import csv, subprocess, sys, unittest, ast
from pathlib import Path
from decimal import Decimal as D
R=Path(__file__).resolve().parents[1]
def rows(path):
    with (R/path).open(newline='',encoding='utf-8') as f: return list(csv.DictReader(f))
class PackageTests(unittest.TestCase):
    def test_import_mapping(self):
        p=subprocess.run([sys.executable,str(R/'data/prepare.py')],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
    def test_stock_baseline(self):
        clean={x['sku']:x for x in rows('data/cleaned/products.csv')}
        expect=rows('reports/expected_stock_reconciliation.csv')
        self.assertEqual(set(clean),{x['sku'] for x in expect})
        total=D(0)
        for e in expect:
            p=clean[e['sku']]; opening=D(p['opening_qty']); minimum=D(p['min_qty']); maximum=D(p['max_qty'])
            ordered=maximum-opening if opening<minimum else D(0)
            self.assertEqual(D(e['receipts']),ordered)
            self.assertEqual(D(e['expected_closing']),opening+ordered)
            self.assertEqual(D(e['expected_purchase_value_usd']),ordered*D(p['unit_cost']))
            total+=ordered*D(p['unit_cost'])
        self.assertEqual(total,D(12276))
    def test_rules(self):
        expected={x['sku']:(D(x['min_qty']),D(x['max_qty'])) for x in rows('data/cleaned/products.csv') if D(x['max_qty'])>0}
        actual={x['sku']:(D(x['min_qty']),D(x['max_qty'])) for x in rows('configuration/reordering_rules.csv')}
        self.assertEqual(actual,expected)
    def test_python_syntax(self):
        for p in R.rglob('*.py'): ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
    def test_no_shared_passwords(self):
        compose=(R/'docker-compose.yml').read_text()
        self.assertIn('127.0.0.1:',compose)
        self.assertIn('${WD_DB_PASSWORD:?',compose)
        self.assertNotIn('WholesaleDemo2026!',compose)
        self.assertIn('.env',(R/'.gitignore').read_text().splitlines())
if __name__=='__main__': unittest.main(verbosity=2)
