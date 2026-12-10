import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_selling.report.order_lines import order_lines
from nortek_erp.nortek_stock import stock_hooks
from nortek_erp.nortek_stock.report.committed_to_orders import committed_to_orders
from nortek_erp.nortek_stock.report.empty_lots import empty_lots
from nortek_erp.setup import install, workspace

ITEM = "S0SW9902"
LOT = "SD26344Z"


class TestStock(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()
		if not frappe.db.exists("Item", ITEM):
			frappe.get_doc({"doctype": "Item", "item_code": ITEM, "item_name": "Stock test white", "stock_uom": "lbs",
				"is_stock_item": 1, "has_batch_no": 1}).insert(ignore_permissions=True)
		if not frappe.db.exists("Batch", LOT):
			frappe.get_doc({"doctype": "Batch", "batch_id": LOT, "item": ITEM, "nortek_box_size": 50,
				"nortek_lot_note": "Reserved For: GUNDERLIN"}).insert(ignore_permissions=True)

	def test_product_type_dropped(self):
		self.assertFalse(frappe.get_meta("Item").has_field("nortek_product_type"))
		self.assertTrue(frappe.get_meta("Batch").has_field("nortek_lot_note"))
		self.assertFalse(frappe.get_meta("Batch").has_field("nortek_reserved_for"))

	def test_fifo_picking(self):
		self.assertEqual(frappe.db.get_single_value("Stock Settings", "pick_serial_and_batch_based_on"), "FIFO")

	def test_empty_lot_flag_and_delete(self):
		frappe.db.set_value("Batch", LOT, {"nortek_empty": 0, "disabled": 0})
		stock_hooks.flag_empty_lots()
		self.assertEqual(frappe.db.get_value("Batch", LOT, "nortek_empty"), 1)
		self.assertIn(LOT, [r["lot"] for r in empty_lots.execute()[1]])
		self.assertEqual(stock_hooks.delete_empty_lots([LOT]), [LOT])
		self.assertEqual(frappe.db.get_value("Batch", LOT, "disabled"), 1)
		self.assertNotIn(LOT, [r["lot"] for r in empty_lots.execute()[1]])
		# Stock coming back clears the flag.
		frappe.db.set_value("Batch", LOT, {"disabled": 0, "batch_qty": 10})
		stock_hooks.flag_empty_lots()
		self.assertEqual(frappe.db.get_value("Batch", LOT, "nortek_empty"), 0)
		frappe.db.set_value("Batch", LOT, "batch_qty", 0)

	def test_committed_report_runs(self):
		columns, rows = committed_to_orders.execute({"short_only": 1})
		self.assertEqual([c["fieldname"] for c in columns][3:6], ["on_hand", "on_orders", "available"])
		self.assertTrue(all(r.available < 0 for r in rows))

	def test_availability(self):
		row = frappe._dict(item_code=ITEM, left_to_ship=40, docstatus=1)
		self.assertEqual(order_lines.availability(row, {ITEM: 50}), "In Stock")
		self.assertEqual(order_lines.availability(row, {ITEM: 30}), "Out of Stock")
		self.assertEqual(order_lines.availability(frappe._dict(row, left_to_ship=0), {}), "Shipped")
		self.assertEqual(order_lines.availability(frappe._dict(row, docstatus=2), {}), "")
		self.assertIn("availability", [c["fieldname"] for c in order_lines.execute({"view": "All"})[0]])

	def test_new_tiles(self):
		for label in ("Inventory (lbs)", "Empty Lots"):
			self.assertIn(label, [c[0] for c in workspace.CARDS])
			self.assertTrue(frappe.db.exists("Number Card", label))
