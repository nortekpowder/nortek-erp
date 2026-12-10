import frappe
from frappe.model.naming import make_autoname
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_product import api as product_api
from nortek_erp.nortek_selling import sales_order
from nortek_erp.nortek_selling.report.order_history import order_history
from nortek_erp.setup import install, selling

CUST = "Phase2 Test Customer"


class TestSelling(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()
		if not frappe.db.exists("Customer", CUST):
			frappe.get_doc({"doctype": "Customer", "customer_name": CUST, "customer_group": "Commercial",
				"territory": "All Territories", "preferred_ship_via": "UPS/COLLECT"}).insert(ignore_permissions=True)

	def _past_due(self, flag, note=None):
		frappe.db.set_value("Customer", CUST, {"nortek_past_due": flag, "nortek_past_due_note": note})

	def test_so_numbering_continues_workbook(self):
		meta = frappe.get_meta("Sales Order")
		self.assertEqual(meta.get_field("naming_series").options, selling.SO_SERIES)
		name = make_autoname(selling.SO_SERIES, "Sales Order")
		self.assertRegex(name, r"^SO\d+$")
		self.assertGreater(int(name[2:]), selling.SO_LAST_WORKBOOK_NUMBER)
		selling.apply()  # re-running never moves the counter back
		self.assertGreater(int(make_autoname(selling.SO_SERIES, "Sales Order")[2:]), int(name[2:]))

	def test_requested_ship_date_label_and_ship_via_fetch(self):
		self.assertEqual(frappe.get_meta("Sales Order Item").get_field("delivery_date").label, "Requested Ship Date")
		f = frappe.get_meta("Sales Order").get_field("nortek_ship_via")
		self.assertEqual((f.fetch_from, f.fetch_if_empty), ("customer.preferred_ship_via", 1))

	def test_past_due_warns_on_new_order(self):
		self._past_due(1, "Call accounting")
		frappe.clear_messages()
		so = frappe.get_doc({"doctype": "Sales Order", "customer": CUST})
		sales_order.warn_past_due(so)
		self.assertTrue(any("past-due" in m.get("message", "") for m in map(frappe.parse_json, frappe.message_log)))
		self.assertIn("Call accounting", sales_order.get_past_due(CUST))
		self._past_due(0)
		self.assertIsNone(sales_order.get_past_due(CUST))

	def test_past_due_blocks_shipping(self):
		self._past_due(1)
		dn = frappe._dict(customer=CUST, is_return=0)
		self.assertRaises(frappe.ValidationError, sales_order.block_past_due_shipment, dn)
		sales_order.block_past_due_shipment(frappe._dict(customer=CUST, is_return=1))  # returns may come back
		self._past_due(0)
		sales_order.block_past_due_shipment(dn)

	def test_create_item_from_order_line(self):
		for code in ("S0SW9902", "TEST-FEE-9902"):
			if frappe.db.exists("Item", code):
				frappe.delete_doc("Item", code, force=True)
		res = product_api.create_item(" s0sw9902 ", "Test White")
		self.assertTrue(res["created"])
		item = frappe.get_doc("Item", "S0SW9902")
		self.assertEqual((item.item_group, item.stock_uom, item.is_stock_item, item.has_batch_no),
			("Custom Color", "lbs", 1, 1))
		self.assertEqual((item.chemistry, item.color_family, item.item_name), ("Super Durable", "White", "Test White"))
		self.assertFalse(product_api.create_item("S0SW9902")["created"])
		product_api.create_item("TEST-FEE-9902")
		fee = frappe.get_doc("Item", "TEST-FEE-9902")
		self.assertEqual((fee.item_group, fee.is_stock_item, fee.code_parsed), ("Other", 0, 0))

	def test_order_history_report_runs(self):
		columns, rows = order_history.execute({"customer": CUST, "lot": "SD26", "po_no": "1"})
		self.assertIn("lot", [c["fieldname"] for c in columns])
		self.assertEqual(rows, [])
		self.assertEqual(order_history._lots(["no-such-line"]), {})
		self.assertTrue(frappe.db.exists("Report", "Order History"))

	def test_no_sales_tax(self):
		for dt in selling.TAX_DOCTYPES:
			meta = frappe.get_meta(dt)
			for f in ("taxes", "taxes_and_charges", "total_taxes_and_charges", "taxes_section"):
				self.assertTrue(meta.get_field(f).hidden, f"{dt}.{f}")
			self.assertTrue(frappe.get_meta(dt + " Item").get_field("item_tax_template").hidden)
		# A default sales tax template (ERPNext's US setup makes "US ST 6%") gets turned off.
		tpl = frappe.new_doc("Sales Taxes and Charges Template")
		tpl.update({"name": "Nortek Test ST", "title": "Nortek Test ST", "is_default": 1, "disabled": 0})
		tpl.db_insert()
		selling.apply()
		self.assertEqual(frappe.db.get_value("Sales Taxes and Charges Template", "Nortek Test ST",
			["disabled", "is_default"]), (1, 0))
