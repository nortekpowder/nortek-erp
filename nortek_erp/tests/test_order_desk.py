import frappe
from frappe.tests import IntegrationTestCase

from nortek_erp.nortek_selling import dashboard
from nortek_erp.nortek_selling.report.order_lines import order_lines
from nortek_erp.setup import install, workspace


class TestOrderDesk(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		install.after_migrate()

	def test_every_view_runs(self):
		for view in order_lines.VIEWS:
			columns, rows = order_lines.execute({"view": view, "search": "so"})
			self.assertIn("left_to_ship", [c["fieldname"] for c in columns])
			self.assertIsInstance(rows, list)

	def test_cards(self):
		for label, method in workspace.CARDS:
			card = frappe.get_doc("Number Card", label)
			self.assertEqual((card.type, card.method), ("Custom", method))
			# Counts and pounds must not render as money.
			self.assertEqual(card.currency or None, workspace.CURRENCY.get(label))
			result = frappe.get_attr(method)()
			self.assertIn("value", result)
		self.assertEqual(dashboard.open_returns()["route"], ["List", "Return Claim"])

	def test_workspace(self):
		ws = frappe.get_doc("Workspace", workspace.WORKSPACE)
		self.assertEqual({c.number_card_name for c in ws.number_cards}, {c[0] for c in workspace.CARDS})
		self.assertIn("Order Lines", [s.link_to for s in ws.shortcuts])
		workspace.apply()  # idempotent
		self.assertEqual(len(frappe.get_doc("Workspace", workspace.WORKSPACE).shortcuts), len(workspace.SHORTCUTS))
