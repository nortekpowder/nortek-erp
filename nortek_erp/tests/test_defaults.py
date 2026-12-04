import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.setup import defaults


class TestNortekDefaults(IntegrationTestCase):
	def test_apply_is_idempotent_and_sets_values(self):
		defaults.apply()
		defaults.apply()
		self.assertEqual(frappe.db.get_single_value("System Settings", "time_zone"), defaults.TIME_ZONE)
		self.assertEqual(frappe.db.get_single_value("Stock Settings", "stock_uom"), defaults.STOCK_UOM)
		self.assertEqual(frappe.db.get_single_value("Stock Settings", "enable_serial_and_batch_no_for_item"), 1)
		self.assertTrue(frappe.db.exists("UOM", defaults.STOCK_UOM))

	def test_perpetual_inventory_off_without_stock(self):
		defaults.apply()
		for name in frappe.get_all("Company", pluck="name"):
			if not frappe.db.exists("Stock Ledger Entry", {"company": name}):
				self.assertFalse(frappe.db.get_value("Company", name, "enable_perpetual_inventory"))

	def test_two_factor_enabled(self):
		defaults.apply()
		self.assertEqual(frappe.db.get_single_value("System Settings", "enable_two_factor_auth"), 1)
		self.assertEqual(frappe.db.get_single_value("System Settings", "two_factor_method"), "OTP App")
		for role in defaults.TWO_FACTOR_ROLES:
			if frappe.db.exists("Role", role):
				self.assertEqual(frappe.db.get_value("Role", role, "two_factor_auth"), 1)
