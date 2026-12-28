import frappe
from frappe import _


def past_due_message(customer):
	row = frappe.db.get_value("Customer", customer, ["nortek_past_due", "nortek_past_due_note"], as_dict=True)
	if not row or not row.nortek_past_due:
		return None
	msg = _("{0} is on the past-due list.").format(frappe.bold(customer))
	if row.nortek_past_due_note:
		msg += "<br>" + frappe.utils.escape_html(row.nortek_past_due_note)
	return msg


def warn_past_due(doc, method=None):
	"""Sales Order.validate: warn (never block) when the customer is past due (Tom, Dec 8)."""
	if doc.flags.nortek_history or not doc.customer or not (doc.is_new() or doc.has_value_changed("customer")):
		return
	msg = past_due_message(doc.customer)
	if msg:
		frappe.msgprint(msg, title=_("Past due account"), indicator="orange")


@frappe.whitelist()
def get_past_due(customer):
	frappe.has_permission("Customer", "read", customer, throw=True)
	return past_due_message(customer)


def block_past_due_shipment(doc, method=None):
	"""Delivery Note.before_submit: past-due accounts can't ship until accounting clears them (Tom, Dec 8).
	Clearing = untick Past Due Account on the customer."""
	if doc.customer and doc.get("is_return") != 1 and frappe.db.get_value("Customer", doc.customer, "nortek_past_due"):
		frappe.throw(
			_("Do not ship: {0} is on the past-due list. Accounting must clear the account first.").format(
				frappe.bold(doc.customer)),
			title=_("Past due account"),
		)
