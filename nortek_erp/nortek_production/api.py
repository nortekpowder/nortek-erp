"""Send sales order lines to production (Tom, Dec 17).

One click on the order makes a Planned batch ticket for each line picked: same product, planned lbs = the line's
qty, due date = the line's requested ship date, linked to the order line. The lot number stays blank until
someone types it in and starts Mixing. A line is never sent twice; the same color can still have several
batches (one per line, for different customers).
"""

import frappe
from frappe import _
from frappe.utils import cint



@frappe.whitelist(methods=["POST"])
def send_to_production(sales_order, lines):
	if isinstance(lines, str):
		lines = frappe.parse_json(lines)
	so = frappe.get_doc("Sales Order", sales_order)
	so.check_permission("read")
	frappe.has_permission("Batch Ticket", "create", throw=True)
	if so.docstatus == 2:
		frappe.throw(_("{0} is cancelled.").format(so.name))
	made, skipped = [], []
	for row in so.items:
		if row.name not in lines:
			continue
		if row.nortek_batch_ticket and frappe.db.exists("Batch Ticket", row.nortek_batch_ticket):
			skipped.append({"line": row.idx, "item_code": row.item_code, "reason": _("already on {0}").format(
				row.nortek_batch_ticket)})
			continue
		if not cint(frappe.db.get_value("Item", row.item_code, "is_stock_item")):
			skipped.append({"line": row.idx, "item_code": row.item_code, "reason": _("not a stocked product")})
			continue
		ticket = frappe.get_doc({
			"doctype": "Batch Ticket", "item_code": row.item_code, "planned_qty": row.stock_qty or row.qty,
			"due_date": row.delivery_date or so.delivery_date, "status": "Planned",
			"orders": [{"sales_order": so.name, "so_detail": row.name, "qty": row.stock_qty or row.qty}],
		}).insert()
		frappe.db.set_value("Sales Order Item", row.name, "nortek_batch_ticket", ticket.name)
		made.append({"line": row.idx, "item_code": row.item_code, "batch_ticket": ticket.name})
	return {"made": made, "skipped": skipped}


@frappe.whitelist()
def next_so_number():
	"""What the next saved sales order will be called, e.g. SO2931."""
	from nortek_erp.setup.selling import SO_SERIES

	prefix = SO_SERIES.split(".")[0]
	current = frappe.db.sql("select current from `tabSeries` where name=%s", prefix)
	return f"{prefix}{(current[0][0] if current else 0) + 1}"
