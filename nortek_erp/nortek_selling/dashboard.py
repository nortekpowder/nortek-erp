"""Order Desk dashboard tiles (Tom, Dec 8; inspired by his own ERP's dashboard, not copied).

Each function is a Number Card "Custom" method: it returns the value and where clicking the card goes.
"""

import frappe
from frappe.utils import add_days, get_first_day, getdate, today

from nortek_erp.nortek_selling.report.order_lines.order_lines import lines

AGED_DAYS = 14


def _card(value, fieldtype="Float", view="Open"):
	return {"value": value, "fieldtype": fieldtype, "route": ["query-report", "Order Lines"],
		"route_options": {"view": view}}


def _open():
	return lines("Open")


@frappe.whitelist()
def open_lines(filters=None):
	return _card(len(_open()), "Int")


@frappe.whitelist()
def backlog_lbs(filters=None):
	return _card(round(sum(r.left_to_ship for r in _open()), 1))


@frappe.whitelist()
def backlog_dollars(filters=None):
	return _card(round(sum(r.left_to_ship * (r.rate or 0) for r in _open()), 2), "Currency")


@frappe.whitelist()
def aged_lines(filters=None):
	cutoff = getdate(add_days(today(), -AGED_DAYS))
	return _card(sum(1 for r in _open() if r.transaction_date and getdate(r.transaction_date) < cutoff), "Int")


@frappe.whitelist()
def past_due_lines(filters=None):
	return _card(len(lines("Past Due")), "Int", "Past Due")


@frappe.whitelist()
def shipped_lbs_this_month(filters=None):
	value = frappe.db.sql(
		"""select ifnull(sum(dni.stock_qty), 0) from `tabDelivery Note Item` dni
		join `tabDelivery Note` dn on dn.name = dni.parent
		where dn.docstatus = 1 and dn.is_return = 0 and dn.posting_date >= %s""",
		get_first_day(today()),
	)[0][0]
	return {"value": float(value), "fieldtype": "Float", "route": ["List", "Delivery Note"]}


@frappe.whitelist()
def open_returns(filters=None):
	return {"value": frappe.db.count("Return Claim", {"status": "Open"}), "fieldtype": "Int",
		"route": ["List", "Return Claim"], "route_options": {"status": "Open"}}


@frappe.whitelist()
def inventory_lbs(filters=None):
	value = frappe.db.sql("select ifnull(sum(actual_qty), 0) from `tabBin`")[0][0]
	return {"value": round(float(value), 1), "fieldtype": "Float", "route": ["query-report", "Committed to Orders"]}


@frappe.whitelist()
def empty_lots(filters=None):
	"""Lots that reached 0 lb and are waiting to be deleted (Tom, Dec 10)."""
	return {"value": frappe.db.count("Batch", {"nortek_empty": 1, "disabled": 0}), "fieldtype": "Int",
		"route": ["query-report", "Empty Lots"]}
