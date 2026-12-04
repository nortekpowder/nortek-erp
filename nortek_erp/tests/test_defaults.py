import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.setup import defaults


class TestNortekDefaults(IntegrationTestCase):
	def test_apply_is_idempotent_and_sets_values(self):
		defaults.apply()
		defaults.apply()
		self.assertEqual(frappe.db.get_single_value("System Settings", "time_zone"), defaults.TIME_ZONE)
		self.assertEqual(frappe.db.get_single_value("Stock Settings", "stock_uom"), defaults.STOCK_UOM)
		self.assertTrue(frappe.db.exists("UOM", defaults.STOCK_UOM))

	def test_perpetual_inventory_off_without_stock(self):
		defaults.apply()
		for name in frappe.get_all("Company", pluck="name"):
			if not frappe.db.exists("Stock Ledger Entry", {"company": name}):
				self.assertFalse(frappe.db.get_value("Company", name, "enable_perpetual_inventory"))
