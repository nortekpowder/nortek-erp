import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_migration.api import upsert_batch
from nortek_erp.setup import install


class TestUpsert(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()

	def test_second_run_updates_not_duplicates(self):
		rec = {"name": "UPS-TEST-1", "item_code": "UPS-TEST-1", "item_name": "Test", "item_group": "Other",
			"stock_uom": "Pound", "is_stock_item": 0, "description": "first"}
		r1 = upsert_batch("Item", [rec])
		self.assertEqual(r1["created"] + r1["unchanged"] + r1["updated"], 1, r1)
		rec["description"] = "second"
		r2 = upsert_batch("Item", [rec])
		self.assertEqual(r2["updated"], 1, r2)
		self.assertEqual(frappe.db.count("Item", {"name": "UPS-TEST-1"}), 1)
		r3 = upsert_batch("Item", [rec])
		self.assertEqual(r3["unchanged"], 1, r3)

	def test_key_field_upsert(self):
		rec = {"customer_name": "Upsert Test Co", "customer_type": "Company", "digit_id": "dig-test-1"}
		upsert_batch("Customer", [rec], key_field="digit_id")
		upsert_batch("Customer", [rec], key_field="digit_id")
		self.assertEqual(frappe.db.count("Customer", {"digit_id": "dig-test-1"}), 1)

	def test_rejects_other_doctypes(self):
		self.assertRaises(frappe.ValidationError, upsert_batch, "User", [{"name": "x"}])
