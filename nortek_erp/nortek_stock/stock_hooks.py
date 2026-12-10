"""Lot rules on stock moves (Tom, Dec 10).

- A lot that reaches 0 lb is flagged Empty, and the Empty Lots report asks to delete it.
"""

import frappe


def flag_empty_lots(doc=None, method=None):
	"""After any stock move (and hourly): mark lots at 0 lb Empty, and clear the mark if stock came back."""
	empty = frappe.db.sql_list("""select name from `tabBatch`
		where ifnull(batch_qty, 0) <= 0 and ifnull(nortek_empty, 0) = 0 and disabled = 0""")
	refilled = frappe.db.sql_list("""select name from `tabBatch`
		where ifnull(batch_qty, 0) > 0 and ifnull(nortek_empty, 0) = 1""")
	for name in empty:
		frappe.db.set_value("Batch", name, "nortek_empty", 1, update_modified=False)
	for name in refilled:
		frappe.db.set_value("Batch", name, "nortek_empty", 0, update_modified=False)
	return {"flagged": len(empty), "cleared": len(refilled)}


@frappe.whitelist(methods=["POST"])
def delete_empty_lots(lots):
	"""Delete = turn off the lot. A lot with stock history can't be removed outright in ERPNext, and turning it
	off drops it from lot lists and pickers while its history stays in Order History."""
	frappe.only_for(("Stock Manager", "Stock User", "System Manager"))
	if isinstance(lots, str):
		lots = frappe.parse_json(lots)
	done = []
	for name in lots:
		if frappe.db.get_value("Batch", name, ["nortek_empty", "disabled"]) == (1, 0):
			frappe.db.set_value("Batch", name, "disabled", 1)
			done.append(name)
	return done
