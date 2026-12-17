import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from nortek_erp.nortek_production import dashboard
from nortek_erp.nortek_production.doctype.batch_ticket.batch_ticket import days_since
from nortek_erp.setup import install, production

ITEM = "P9SB9903"


def new_ticket(**kw):
	return frappe.get_doc({"doctype": "Batch Ticket", "item_code": ITEM, "planned_qty": 500, **kw}).insert(
		ignore_permissions=True)


class TestBatchTicket(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()
		if not frappe.db.exists("Item", ITEM):
			frappe.get_doc({"doctype": "Item", "item_code": ITEM, "item_name": "Batch test black", "stock_uom": "lbs",
				"is_stock_item": 1, "has_batch_no": 1}).insert(ignore_permissions=True)

	def test_steps_in_order_with_weights(self):
		t = new_ticket(rush=1)
		self.assertEqual(t.status, "Planned")
		self.assertFalse(t.lot_no)  # never assigned automatically
		self.assertEqual(t.start_step(crew="Mike"), "Mixing")
		self.assertEqual(t.steps[0].start_weight, 500)  # starts from the planned lbs
		self.assertEqual(str(t.mixing_date), today())
		self.assertRaises(frappe.ValidationError, t.start_step)  # Mixing still running
		t.stop_step(finish_weight=498, notes="ok")
		self.assertEqual(t.start_step(), "QC")
		self.assertEqual(t.steps[1].start_weight, 498)  # last step's finish weight carries over
		self.assertEqual(t.steps[1].crew, "Mike")
		t.stop_step(finish_weight=497, qc_result="Pass")
		self.assertEqual(t.qc_result, "Pass")
		self.assertEqual(t.start_step(start_weight=490), "Extruding")
		self.assertEqual(t.steps[2].start_weight, 490)  # typed weight wins
		t.stop_step(finish_weight=470)
		self.assertEqual(t.start_step(), "Grinding")
		self.assertRaises(frappe.ValidationError, t.complete)  # Grinding not stopped yet
		t.stop_step(finish_weight=465)
		self.assertIsNone(t.next_step())
		self.assertRaises(frappe.ValidationError, t.start_step)
		self.assertTrue(all(r.hours is not None for r in t.steps))
		# Complete needs a hand-typed lot and a shelf location.
		self.assertRaises(frappe.ValidationError, t.complete)
		self.assertRaises(frappe.ValidationError, t.complete, lot_no="sd26349a ")
		self.assertEqual(frappe.db.get_value("Batch Ticket", t.name, "status"), "Grinding")

	def test_status_cannot_be_dragged(self):
		t = new_ticket()
		t.status = "Complete"
		self.assertRaises(frappe.ValidationError, t.save)

	def test_lot_typed_by_hand(self):
		t = new_ticket(lot_no=" sd26349b ")
		self.assertEqual(t.lot_no, "SD26349B")
		self.assertRaises(frappe.ValidationError, new_ticket, lot_no="SD26349B")  # one ticket per lot

	def test_days_since_mixing(self):
		self.assertIsNone(days_since(None))
		self.assertEqual(days_since(add_days(today(), -3)), 3)
		self.assertEqual(days_since(add_days(today(), -3), add_days(today(), -1)), 2)

	def test_board_and_tiles(self):
		board = frappe.get_doc("Kanban Board", production.BOARD)
		self.assertEqual([c.column_name for c in board.columns], [c for c, _ in production.COLUMNS])
		self.assertEqual(board.field_name, "status")
		production.apply()  # idempotent
		self.assertEqual(len(frappe.get_doc("Kanban Board", production.BOARD).columns), len(production.COLUMNS))
		new_ticket(rush=1, due_date=add_days(today(), -1))
		self.assertGreaterEqual(dashboard.rush_batches()["value"], 1)
		self.assertGreaterEqual(dashboard.overdue_batches()["value"], 1)
		self.assertGreaterEqual(dashboard.batches_in_production()["value"], 1)

	def test_custom_line_flag(self):
		from nortek_erp.nortek_selling.report.order_lines import order_lines

		row = frappe._dict(item_group="Custom Color", docstatus=1, left_to_ship=50, lot="")
		order_lines.flag_custom(row, [])
		self.assertEqual((row.needs_lot, row.batch_ticket), (1, ""))
		ticket = frappe._dict(name="BT-26-0009", status="Mixing", lot_no=None)
		order_lines.flag_custom(row, [ticket])
		self.assertEqual((row.needs_lot, row.batch_ticket), (1, "BT-26-0009 (Mixing)"))  # still no lot
		order_lines.flag_custom(row, [frappe._dict(ticket, lot_no="SD26351A")])
		self.assertEqual((row.needs_lot, row.lot), (0, "SD26351A"))
		stock = frappe._dict(item_group="Stock Color", docstatus=1, left_to_ship=50, lot="")
		order_lines.flag_custom(stock, [])
		self.assertEqual(stock.needs_lot, 0)  # only custom colors are flagged
		self.assertIn("batch_ticket", [c["fieldname"] for c in order_lines.execute({"view": "Needs Batch Ticket"})[0]])

	def test_send_order_lines_to_production(self):
		from nortek_erp.nortek_production import api

		customer = frappe.get_all("Customer", pluck="name", limit=1)
		if not customer:
			customer = [frappe.get_doc({"doctype": "Customer", "customer_name": "Batch Test Co"}).insert().name]
		so = frappe.get_doc({"doctype": "Sales Order", "customer": customer[0], "transaction_date": today(),
			"delivery_date": add_days(today(), 7), "company": frappe.get_all("Company", pluck="name", limit=1)[0]
			if frappe.get_all("Company", limit=1) else None,
			"items": [{"item_code": ITEM, "qty": 300, "rate": 10, "delivery_date": add_days(today(), 5)},
				{"item_code": ITEM, "qty": 50, "rate": 10, "delivery_date": add_days(today(), 9)}]})
		if not so.company:
			return  # CI site has no company; checked on dev
		so.insert()
		first, second = so.items[0].name, so.items[1].name
		res = api.send_to_production(so.name, [first])
		self.assertEqual(len(res["made"]), 1)
		t = frappe.get_doc("Batch Ticket", res["made"][0]["batch_ticket"])
		self.assertEqual((t.item_code, t.planned_qty, t.status, t.lot_no), (ITEM, 300, "Planned", None))
		self.assertEqual(str(t.due_date), add_days(today(), 5))
		self.assertEqual((t.orders[0].sales_order, t.orders[0].so_detail), (so.name, first))
		self.assertEqual(frappe.db.get_value("Sales Order Item", first, "nortek_batch_ticket"), t.name)
		# No duplicate for the same line; another line of the same color gets its own batch.
		res = api.send_to_production(so.name, [first, second])
		self.assertEqual((len(res["made"]), len(res["skipped"])), (1, 1))
		# Deleting the ticket frees the line again.
		t.delete()
		self.assertFalse(frappe.db.get_value("Sales Order Item", first, "nortek_batch_ticket"))

	def test_next_so_number(self):
		from nortek_erp.nortek_production import api

		self.assertRegex(api.next_so_number(), r"^SO\d+$")
