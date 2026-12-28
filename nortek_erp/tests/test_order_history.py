import datetime

import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_migration import history_load
from nortek_erp.nortek_shipping.report.shipped_today import shipped_today
from nortek_erp.setup import install


class TestOrderHistory(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()

	def _rec(self, **kw):
		return {"source_key": "wbship:test-1", "ship_date": datetime.date(2026, 3, 2), "sales_order": "SO999999",
			"customer": None, "customer_name": "OLD NAME INC", "item_code": "NO-SUCH-CODE", "item_name": "White",
			"lot_no": "SD26061A", "qty": 50.0, "rate": 10.0, "amount": 500.0, "ship_method": "UPS/COLLECT",
			"tracking_no": "1ZTEST", "bol_no": "SO999999-1", "freight_cost": 12.5, "freight_billed": 15.0,
			"notes": None, **kw}

	def test_shipment_log_load_is_idempotent(self):
		res = history_load.load_shipments([self._rec()])
		self.assertEqual((res["created"], res["errors"]), (1, 0))
		doc = frappe.get_doc("Shipment Log", {"source_key": "wbship:test-1"})
		# An order or product the ERP doesn't have is left blank, not invented.
		self.assertEqual((doc.sales_order, doc.item_code, doc.lot_no), (None, None, "SD26061A"))
		self.assertEqual(history_load.load_shipments([self._rec()])["unchanged"], 1)
		self.assertEqual(history_load.load_shipments([self._rec(tracking_no="1ZNEW")])["updated"], 1)
		self.assertEqual(frappe.db.count("Shipment Log", {"source_key": "wbship:test-1"}), 1)

	def test_shipped_today_includes_history(self):
		history_load.load_shipments([self._rec(source_key="wbship:test-2", ship_date=datetime.date(2026, 3, 3))])
		_, rows, _, _, summary = shipped_today.execute({"from_date": "2026-03-03", "to_date": "2026-03-03"})
		self.assertIn("SD26061A", [r.lot for r in rows])
		self.assertGreaterEqual(summary[0]["value"], 1)

	def test_history_fields(self):
		self.assertTrue(frappe.get_meta("Sales Order").get_field("nortek_history").read_only)
		self.assertTrue(frappe.get_meta("Sales Order Item").get_field("nortek_line_note").allow_on_submit)
