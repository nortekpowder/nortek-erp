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


class TestNortekLayout(IntegrationTestCase):
	def test_item_list_shows_code_then_name(self):
		from nortek_erp.setup import install

		install.after_migrate()
		frappe.clear_cache(doctype="Item")
		meta = frappe.get_meta("Item")
		self.assertEqual(meta.title_field, "item_code")
		self.assertTrue(meta.get_field("item_name").in_list_view)
		self.assertTrue(meta.get_field("item_group").in_list_view)
		self.assertLess(meta.get_field("item_name").idx, meta.get_field("item_group").idx)

	def test_workbook_uses_site_uom(self):
		from nortek_erp.nortek_migration import workbook

		self.assertEqual(workbook.STOCK_UOM, defaults.STOCK_UOM)
		self.assertTrue(frappe.db.exists("UOM", "lbs"))
