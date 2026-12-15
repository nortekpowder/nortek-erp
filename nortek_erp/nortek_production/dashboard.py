"""Production tiles on the Order Desk (Tom, Dec 15)."""

import frappe
from frappe.utils import today

IN_PRODUCTION = ("not in", ("Complete",))


def _card(value, filters):
	return {"value": value, "fieldtype": "Int", "route": ["List", "Batch Ticket"], "route_options": filters}


@frappe.whitelist()
def batches_in_production(filters=None):
	return _card(frappe.db.count("Batch Ticket", {"status": IN_PRODUCTION}), {"status": ["!=", "Complete"]})


@frappe.whitelist()
def rush_batches(filters=None):
	return _card(frappe.db.count("Batch Ticket", {"status": IN_PRODUCTION, "rush": 1}),
		{"status": ["!=", "Complete"], "rush": 1})


@frappe.whitelist()
def overdue_batches(filters=None):
	return _card(frappe.db.count("Batch Ticket", {"status": IN_PRODUCTION, "due_date": ("<", today())}),
		{"status": ["!=", "Complete"], "due_date": ["<", today()]})
