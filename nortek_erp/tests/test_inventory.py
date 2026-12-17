import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_stock import boxes
from nortek_erp.nortek_stock.report.inventory import inventory
from nortek_erp.setup import install, workspace


class TestInventory(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()

	def test_split(self):
		self.assertEqual(boxes.split(343.4, 50), (6, 43.4))
		self.assertEqual(boxes.split(100, 50), (2, 0))
		self.assertEqual(boxes.split(12, 0), (0, 12))

	def test_move_like_the_sheet(self):
		# SD26068A: 10 boxes + 48.4 lb; 4 boxes and a 5 lb sample ship -> 6 boxes + 43.4 lb.
		self.assertEqual(boxes.move(10, 48.4, 50, -205, 343.4), (6, 43.4))
		# Partial too small for a 25 lb half box: a full box is opened.
		self.assertEqual(boxes.move(3, 10, 50, -25, 135), (2, 35))
		# Partial bigger than a box (as typed in the sheet) is left alone.
		self.assertEqual(boxes.move(0, 105, 50, -50, 55), (0, 55))
		# Stock back in (a cancelled shipment).
		self.assertEqual(boxes.move(6, 43.4, 50, 205, 548.4), (10, 48.4))
		# Counts that don't add up to the lbs are rebuilt from the lbs.
		self.assertEqual(boxes.move(1, 0, 50, -10, 90), (1, 40))

	def test_split_note(self):
		self.assertEqual(inventory.split_note("Reserved For: GUNDERLIN\ntop shelf\nLocation on the workbook: B3-4/R6"),
			("GUNDERLIN", "top shelf; Location on the workbook: B3-4/R6"))
		self.assertEqual(inventory.split_note(None), ("", ""))

	def test_report_runs(self):
		columns, rows = inventory.execute({"search": "sd"})
		self.assertEqual([c["fieldname"] for c in columns][:7],
			["item_code", "item_name", "lot", "qty", "box_size", "full_boxes", "partial_lb"])
		self.assertEqual(columns[0]["fieldtype"], "Data")  # code only, no description
		self.assertIn("Inventory", [s[0] for s in workspace.SHORTCUTS])
