import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_shipping import daily, shipment
from nortek_erp.nortek_shipping.doctype.nortek_shipping_settings.nortek_shipping_settings import recipients
from nortek_erp.nortek_shipping.report.shipped_today import shipped_today
from nortek_erp.setup import install, shipping


class TestShipping(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()

	def test_bol_number_like_the_workbook(self):
		self.assertEqual(shipment.next_bol_number("SO2932", []), "SO2932-1")
		self.assertEqual(shipment.next_bol_number("SO2932", ["SO2932-1", "SO2932-2"]), "SO2932-3")
		# Gaps aren't reused, other orders don't count, letter case doesn't matter.
		self.assertEqual(shipment.next_bol_number("SO2932", ["SO2932-3", "so2932-1", "SO29321-9", None]), "SO2932-4")

	def test_plan_picks_oldest_first_and_split(self):
		lots = [("SD26001A", "R1-1", 100), ("SD26002A", "B3-4", 343.4), ("SD26003A", "R2-1", 50)]
		self.assertEqual(shipment.plan_picks(50, lots), [("SD26001A", "R1-1", 50)])
		self.assertEqual(shipment.plan_picks(150, lots), [("SD26001A", "R1-1", 100), ("SD26002A", "B3-4", 50)])
		# More than is on hand: the rest is left without a lot.
		self.assertEqual(shipment.plan_picks(500, lots)[-1], (None, None, 6.6))
		self.assertEqual(shipment.plan_picks(10, []), [(None, None, 10)])

	def test_order_candidates(self):
		stock = [("SD26001A", "R1-1", 100), ("SD26349T", "R5-2", 465)]
		# The batch ticket's lot goes first; lbs already picked on the shipment are taken off.
		self.assertEqual(shipment.order_candidates(stock, "sd26349t"), [("SD26349T", "R5-2", 465), ("SD26001A", "R1-1", 100)])
		self.assertEqual(shipment.order_candidates(stock, None, {("SD26001A", "R1-1"): 100}), [("SD26349T", "R5-2", 465)])

	def test_boxes_for(self):
		self.assertEqual(shipment.boxes_for(343.4, 50), 7)
		self.assertEqual(shipment.boxes_for(100, 50), 2)
		self.assertEqual(shipment.boxes_for(5, 0), 0)

	def test_print_formats_and_fields(self):
		for name in shipping.FORMATS:
			pf = frappe.get_doc("Print Format", name)
			self.assertEqual((pf.doc_type, pf.print_format_type), ("Delivery Note", "Jinja"))
		self.assertIn("NMFC# 149980-01", frappe.db.get_value("Print Format", "Nortek BOL", "html"))
		meta = frappe.get_meta("Delivery Note")
		for f in ("nortek_tracking_no", "nortek_freight_cost", "nortek_ship_via", "nortek_bol_notes"):
			self.assertTrue(meta.get_field(f).allow_on_submit, f)
		self.assertTrue(meta.get_field("nortek_bol_no").read_only)

	def test_shipped_today_report(self):
		columns, _rows, _, _, summary = shipped_today.execute({})
		self.assertEqual([c["fieldname"] for c in columns][:7],
			["ship_date", "sales_order", "customer", "item_code", "item_name", "lot", "qty"])
		self.assertEqual(summary[0]["label"], "Shipments")

	def test_freight_once_per_shipment(self):
		rows = [frappe._dict(delivery_note="A", qty=50, amount=400, freight_cost=None, tracking_no=""),
			frappe._dict(delivery_note="A", qty=25, amount=200, freight_cost=None, tracking_no=""),
			frappe._dict(delivery_note="B", qty=10, amount=90, freight_cost=35, tracking_no="1Z")]
		s = shipped_today.summary(rows)
		self.assertEqual((s["shipments"], s["lbs"], s["freight"], s["no_tracking"]), (2, 85, 35, 1))

	def test_email(self):
		self.assertEqual(recipients("a@x.com\n b@x.com, c@x.com\n"), ["a@x.com", "b@x.com", "c@x.com"])
		s = {"shipments": 2, "lbs": 1234.5, "amount": 10, "freight": 0, "no_tracking": 0}
		self.assertIn("2 shipments, 1,234.5 lb", daily.subject("2026-12-22", s))
		html = daily.body("2026-12-22", [frappe._dict(customer="<Acme>", qty=50, freight_cost=None)], s)
		self.assertIn("&lt;Acme&gt;", html)
		# No recipients: nothing is sent.
		settings = frappe.get_single("Nortek Shipping Settings")
		settings.shipped_today_recipients = ""
		settings.save()
		self.assertIsNone(daily.send_shipped_today())
