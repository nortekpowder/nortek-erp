import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.setup import install


class TestItemCodeFields(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()

	def _item(self, code):
		if frappe.db.exists("Item", code):
			frappe.delete_doc("Item", code, force=True)
		return frappe.get_doc(
			{"doctype": "Item", "item_code": code, "item_name": code, "item_group": "Stock Color",
			 "stock_uom": "Pound", "is_stock_item": 1}
		).insert()

	def test_parsed_on_save(self):
		item = self._item("S0SW23")
		self.assertEqual(item.chemistry, "Super Durable")
		self.assertEqual((item.gloss_nominal, item.gloss_min, item.gloss_max), (5, 2, 8))
		self.assertEqual((item.surface, item.color_family, item.match_number), ("Smooth", "White", 23))
		self.assertEqual(item.code_parsed, 1)

	def test_non_matching_code_blank(self):
		item = self._item("PPC-107SDWB-0125N")
		self.assertEqual(item.code_parsed, 0)
		self.assertFalse(item.chemistry)

	def test_filter_by_attributes(self):
		self._item("P8SR10")
		found = frappe.get_all("Item", filters={"surface": "Smooth", "color_family": "Red", "gloss_nominal": 85},
			pluck="name")
		self.assertIn("P8SR10", found)

	def test_item_groups_exist(self):
		for g in ("Stock Color", "Custom Color", "Raw Material", "Fee/Misc"):
			self.assertTrue(frappe.db.exists("Item Group", g))
