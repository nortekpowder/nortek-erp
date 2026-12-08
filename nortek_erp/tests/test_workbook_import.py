import io

import frappe
import openpyxl
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_migration import api
from nortek_erp.setup import install

CUST_HDR = ["Customer Name", "Status", "Ship-To Street", "Ship City", "Ship State", "Ship ZIP", "Ship Country",
	"Bill-To Street", "Bill City", "Bill State", "Bill ZIP", "Bill Country", "Main Contact", "Title", "Phone",
	"Email", "Other Contacts", "Payment Terms", "Preferred Ship Via", "Sales Rep", "Website", "Notes"]


def _sheet(wb, name, header, rows):
	ws = wb.create_sheet(name)
	ws.append([name])
	ws.append(["help"])
	ws.append(header)
	for r in rows:
		ws.append(r)


LOCATION_ROW = ["WB Test Coating - Utica", "Active", "2 Side St", "Utica", "NY", "13501", "US", "PO Box 9", "Utica",
	"NY", "13501", "US", "Lou Site", None, None, "lou@wbtest.test", None, "ACH", None, None, None, None]


def _workbook_bytes(extra_rows=(), stock_price=(), returns=()):
	wb = openpyxl.Workbook()
	wb.remove(wb.active)
	_sheet(wb, "Customers", CUST_HDR, [
		["WB Test Coating", "Archived", "1 Main St", "Rome", "NY", "3440", "US", None, None, None, None, None,
		 "Jane Doe", None, "315-555-0100", "jane@wbtest.test", None, "Net 30", "UPS/COLLECT", "WB Test Rep", None,
		 None], *extra_rows])
	_sheet(wb, "Products", ["Product Code", "Short Code", "Description"], [["S0SW9901", "W991", "WB White"]])
	_sheet(wb, "Stock Price", ["Short Code", "Product Code", "Description", "50 LB - PER LB"], list(stock_price))
	if returns:
		_sheet(wb, "Returns", ["Claim ID", "Date Opened", "Customer"], list(returns))
	_sheet(wb, "Inventory", ["Type", "Short Code", "Product Code", "Description"], [])
	_sheet(wb, "Sales Orders", ["Date", "SO #", "Customer", "PO", "Product Code", "Desc"], [])
	_sheet(wb, "Shipments", ["Ship Date", "SO #", "Customer", "Product Code", "Description"], [])
	buf = io.BytesIO()
	wb.save(buf)
	return buf.getvalue()


class TestWorkbookImport(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()
		# The CI site skips the setup wizard, which is what normally creates the default address template.
		if not frappe.db.exists("Address Template", {"is_default": 1}):
			frappe.get_doc({"doctype": "Address Template", "country": "United States", "is_default": 1,
				"template": "{{ address_line1 }}<br>{{ city }}, {{ state }} {{ pincode }}"}).insert(
				ignore_permissions=True)

	def test_import_is_idempotent(self):
		f = frappe.get_doc({"doctype": "File", "file_name": "wb-test.xlsx", "content": _workbook_bytes(),
			"is_private": 1}).insert(ignore_permissions=True)
		first = api.run_workbook_import(f.name)
		self.assertEqual(first["state"], "done", first.get("error"))
		for res in first["results"]:
			self.assertEqual(res["errors"], 0, res)
		second = api.run_workbook_import(f.name)
		self.assertEqual(second["state"], "done", second.get("error"))

		self.assertEqual(frappe.db.count("Customer", {"customer_name": "WB Test Coating"}), 1)
		cust = frappe.get_doc("Customer", {"customer_name": "WB Test Coating"})
		self.assertEqual(cust.payment_terms, "Net 30")
		self.assertEqual(cust.preferred_ship_via, "UPS/COLLECT")
		self.assertEqual(cust.disabled, 0)
		self.assertEqual(frappe.db.get_value("Address", {"nortek_source_key": "wb:WB Test Coating:ship"}, "pincode"),
			"03440")
		self.assertTrue(frappe.db.exists("Contact", {"nortek_source_key": "wb:WB Test Coating:main"}))
		item = frappe.get_doc("Item", "S0SW9901")
		self.assertEqual((item.chemistry, item.short_code, item.has_batch_no), ("Super Durable", "W991", 1))
		for res in second["results"]:
			self.assertEqual(res["errors"], 0, res)
			self.assertEqual(res["created"], 0, res)

	def test_deleted_payment_terms_stay_deleted(self):
		f = frappe.get_doc({"doctype": "File", "file_name": "wb-test-terms.xlsx", "content": _workbook_bytes(),
			"is_private": 1}).insert(ignore_permissions=True)
		api.run_workbook_import(f.name)
		frappe.db.set_value("Customer", {"customer_name": "WB Test Coating"}, "payment_terms", None)
		# Keep one other template so the site isn't empty (an empty site gets the seed set again).
		if not frappe.db.exists("Payment Terms Template", "Net 99 Test"):
			frappe.get_doc({"doctype": "Payment Terms Template", "template_name": "Net 99 Test", "terms": [
				{"invoice_portion": 100, "due_date_based_on": "Day(s) after invoice date", "credit_days": 99}]}
			).insert(ignore_permissions=True)
		frappe.delete_doc("Payment Terms Template", "Net 30", force=True)
		try:
			res = api.run_workbook_import(f.name)
			self.assertEqual(res["state"], "done", res.get("error"))
			self.assertFalse(frappe.db.exists("Payment Terms Template", "Net 30"))
			cust = frappe.get_doc("Customer", {"customer_name": "WB Test Coating"})
			self.assertFalse(cust.payment_terms)
			self.assertIn("Payment terms in workbook: Net 30", cust.customer_details)
		finally:
			if not frappe.db.exists("Payment Terms Template", "Net 30"):
				frappe.get_doc({"doctype": "Payment Terms Template", "template_name": "Net 30", "terms": [
					{"invoice_portion": 100, "due_date_based_on": "Day(s) after invoice date", "credit_days": 30}]}
				).insert(ignore_permissions=True)
			frappe.db.commit()

	def test_location_rows_fold_into_parent(self):
		# What an earlier load left behind: the location as its own customer, with its own bill-to and ship-to.
		loc = "WB Test Coating - Utica"
		if not frappe.db.exists("Customer", loc):
			frappe.get_doc({"doctype": "Customer", "customer_name": loc, "customer_group": "Commercial",
				"territory": "All Territories"}).insert(ignore_permissions=True)
		for kind, line in (("bill", "PO Box 9"), ("ship", "2 Side St")):
			if not frappe.db.exists("Address", {"nortek_source_key": f"wb:{loc}:{kind}"}):
				frappe.get_doc({"doctype": "Address", "address_title": loc, "address_type": "Billing",
					"address_line1": line, "city": "Utica", "country": "United States",
					"nortek_source_key": f"wb:{loc}:{kind}",
					"links": [{"link_doctype": "Customer", "link_name": loc}]}).insert(ignore_permissions=True)
		frappe.db.commit()

		f = frappe.get_doc({"doctype": "File", "file_name": "wb-test-fold.xlsx",
			"content": _workbook_bytes([LOCATION_ROW]), "is_private": 1}).insert(ignore_permissions=True)
		for _ in range(2):  # the second run must be a no-op
			res = api.run_workbook_import(f.name)
			self.assertEqual(res["state"], "done", res.get("error"))
			self.assertEqual(res["cleanup"]["kept"], [])

		self.assertFalse(frappe.db.exists("Customer", loc))
		self.assertFalse(frappe.db.exists("Address", {"nortek_source_key": f"wb:{loc}:bill"}))
		ship = frappe.get_doc("Address", {"nortek_source_key": f"wb:{loc}:ship"})
		self.assertEqual([(l.link_doctype, l.link_name) for l in ship.links], [("Customer", "WB Test Coating")])
		self.assertEqual((ship.address_title, ship.is_shipping_address, ship.is_primary_address), ("Utica", 0, 0))
		own = frappe.db.get_value("Address", {"nortek_source_key": "wb:WB Test Coating:ship"}, "is_shipping_address")
		self.assertEqual(own, 1)
		contact = frappe.get_doc("Contact", {"nortek_source_key": f"wb:{loc}:main"})
		self.assertEqual([l.link_name for l in contact.links], ["WB Test Coating"])
		self.assertEqual(frappe.db.get_value("Customer", {"customer_name": "WB Test Coating"}, "payment_terms"), "Net 30")

	def test_customer_family(self):
		mw = "Mid-West Innovators, Inc."
		divs = [[f"{mw} - {d}", "Active", f"{i} Shop Rd", "Alpena", "MI", "49707", "US", "P.O. BOX 1031", "Alpena",
			"MI", "49707", "US", "Jessi Reed", None, None, "jessi@mwi.test", None, "Net 30", None, None, None, None]
			for i, d in enumerate(["Husky Products", "Pike MFG. Corp"], 1)]
		# A duplicate contact left by an earlier load, before contacts were shared across divisions.
		dup = f"wb:{mw} - Pike MFG. Corp:main"
		if not frappe.db.exists("Contact", {"nortek_source_key": dup}):
			frappe.get_doc({"doctype": "Contact", "first_name": "Jessi", "last_name": "Reed",
				"nortek_source_key": dup}).insert(ignore_permissions=True)
			frappe.db.commit()
		f = frappe.get_doc({"doctype": "File", "file_name": "wb-test-family.xlsx",
			"content": _workbook_bytes(divs), "is_private": 1}).insert(ignore_permissions=True)
		for _ in range(2):
			res = api.run_workbook_import(f.name)
			self.assertEqual(res["state"], "done", res.get("error"))
			for r in res["results"]:
				self.assertEqual(r["errors"], 0, r)

		self.assertEqual(frappe.db.get_value("Customer", {"customer_name": mw}, "customer_group"), "Mid-West Innovators")
		self.assertEqual(frappe.db.get_value("Customer", {"customer_name": f"{mw} - Pike MFG. Corp"}, "customer_group"),
			"Mid-West Innovators")
		self.assertFalse(frappe.db.exists("Contact", {"nortek_source_key": dup}))
		jessi = frappe.get_doc("Contact", {"nortek_source_key": f"wb:{mw} - Husky Products:main"})
		self.assertEqual({l.link_name for l in jessi.links}, {mw, f"{mw} - Husky Products", f"{mw} - Pike MFG. Corp"})
		self.assertEqual(frappe.db.get_value("Address", {"nortek_source_key": f"wb:{mw}:bill"}, "is_primary_address"), 1)

	def test_prices_and_returns(self):
		import datetime

		from nortek_erp.setup import selling

		claim = "RMA-2026-901"
		f = frappe.get_doc({"doctype": "File", "file_name": "wb-test-prices.xlsx", "is_private": 1,
			"content": _workbook_bytes(stock_price=[["W991", "S0SW9901", "WB White", 12.5]],
				returns=[[claim, datetime.datetime(2026, 7, 15), "WB Test Coating"]])}).insert(ignore_permissions=True)
		for _ in range(2):
			res = api.run_workbook_import(f.name)
			self.assertEqual(res["state"], "done", res.get("error"))
			for r in res["results"]:
				self.assertEqual(r["errors"], 0, r)
		self.assertEqual(frappe.db.get_value("Item Price", {"item_code": "S0SW9901",
			"price_list": selling.PRICE_LIST}, "price_list_rate"), 12.5)
		self.assertEqual(frappe.db.count("Item Price", {"item_code": "S0SW9901"}), 1)
		doc = frappe.get_doc("Return Claim", claim)
		self.assertEqual((doc.status, str(doc.date_opened)), ("Open", "2026-07-15"))
		# New claims continue after the highest imported number.
		new = frappe.get_doc({"doctype": "Return Claim", "date_opened": "2026-12-08",
			"customer": doc.customer}).insert()
		self.assertGreater(int(new.name.rsplit("-", 1)[1]), 901 if new.name.startswith("RMA-2026-") else 0)
		# Tier pricing rules exist on Stock Color items.
		for title, min_qty, max_qty, adder in selling.PRICE_TIERS:
			rule = frappe.get_doc("Pricing Rule", {"title": title})
			self.assertEqual((rule.margin_type, rule.margin_rate_or_amount, rule.min_qty), ("Amount", adder, min_qty))
			self.assertEqual([g.item_group for g in rule.item_groups], ["Stock Color"])
