import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_selling.doctype.return_claim.return_claim import refresh_days_open


class TestReturnClaim(IntegrationTestCase):
	def _customer(self):
		name = "Returns Test Customer"
		if not frappe.db.exists("Customer", name):
			frappe.get_doc({"doctype": "Customer", "customer_name": name, "customer_group": "Commercial",
				"territory": "All Territories"}).insert(ignore_permissions=True)
		return name

	def test_status_and_days_open(self):
		c = frappe.get_doc({"doctype": "Return Claim", "customer": self._customer(), "date_opened": "2026-07-15",
			"lot_no": " sd26149d ", "issue_category": "Clumpy"}).insert()
		self.assertTrue(c.name.startswith("RMA-"))
		self.assertEqual((c.status, c.lot_no), ("Open", "SD26149D"))
		self.assertGreater(c.days_open, 100)
		c.date_closed = "2026-07-20"
		c.save()
		self.assertEqual((c.status, c.days_open), ("Closed", 5))
		refresh_days_open()  # leaves closed claims alone
		self.assertEqual(frappe.db.get_value("Return Claim", c.name, "days_open"), 5)
