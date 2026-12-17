"""Order lines: one row per sales order line, like the workbook's Sales Orders tab (Tom, Dec 8).

The View filter works like tabs: Open, Past Due, Needs Batch Ticket, Drafts, Shipped, Cancelled, All. Search
matches the SO #, customer, customer PO, product code or lot.

Custom Color lines that still have no lot are flagged orange (Tom, Dec 17): no batch ticket with a lot number lists
the order for that product yet. The Batch Ticket column shows the ticket and its step once there is one.
"""

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, today

from nortek_erp.nortek_selling.report.order_history.order_history import _lots
from nortek_erp.nortek_stock.report.committed_to_orders.committed_to_orders import on_hand

VIEWS = ("Open", "Past Due", "Needs Batch Ticket", "Drafts", "Shipped", "Cancelled", "All")
OPEN_STATUSES = ("Closed", "Completed", "Cancelled")
CUSTOM_GROUP = "Custom Color"
MAX_ROWS = 5000


def execute(filters=None):
	f = frappe._dict(filters or {})
	view = f.view or "Open"
	rows = lines("Open" if view == "Needs Batch Ticket" else view, customer=f.customer)
	lots = _lots([r.so_detail for r in rows])
	stock = on_hand([r.item_code for r in rows])
	tickets = batch_tickets([r.sales_order for r in rows])
	for r in rows:
		r.lot = ", ".join(sorted(lots.get(r.so_detail, [])))
		r.availability = availability(r, stock)
		flag_custom(r, tickets.get((r.sales_order, r.item_code), []))
	if view == "Needs Batch Ticket":
		rows = [r for r in rows if r.needs_lot]
	if f.search:
		q = f.search.strip().lower()
		rows = [r for r in rows if any(q in str(r.get(k) or "").lower()
			for k in ("sales_order", "customer", "po_no", "item_code", "lot"))]
	return _columns(), rows


def lines(view="Open", customer=None):
	conds, values = [], {}
	if view == "Drafts":
		conds.append("so.docstatus = 0")
	elif view == "Cancelled":
		conds.append("so.docstatus = 2")
	elif view == "Shipped":
		conds.append("so.docstatus = 1 and soi.delivered_qty >= soi.qty")
	elif view in ("Open", "Past Due"):
		conds.append("so.docstatus = 1 and soi.delivered_qty < soi.qty and so.status not in %(closed)s")
		values["closed"] = OPEN_STATUSES
		if view == "Past Due":
			conds.append("soi.delivery_date < %(today)s")
			values["today"] = today()
	else:
		conds.append("so.docstatus < 3")
	if customer:
		conds.append("so.customer = %(customer)s")
		values["customer"] = customer
	rows = frappe.db.sql(
		f"""
		select so.transaction_date, so.name as sales_order, so.customer, so.po_no, so.nortek_ship_via as ship_via,
			soi.item_code, soi.item_name, soi.item_group, soi.qty, soi.delivered_qty, soi.rate, soi.amount, soi.delivery_date,
			so.status, so.docstatus, soi.name as so_detail
		from `tabSales Order Item` soi join `tabSales Order` so on so.name = soi.parent
		where {" and ".join(conds)}
		order by soi.delivery_date, so.name, soi.idx
		limit {MAX_ROWS}
		""",
		values,
		as_dict=True,
	)
	now = getdate(today())
	for r in rows:
		r.left_to_ship = max((r.qty or 0) - (r.delivered_qty or 0), 0)
		r.days_open = date_diff(now, r.transaction_date) if r.transaction_date else None
		r.status = {0: "Draft", 2: "Cancelled"}.get(r.docstatus, r.status)
	return rows


def batch_tickets(sales_orders):
	"""(sales order, product) -> batch tickets that list that order."""
	out = {}
	if not sales_orders:
		return out
	for t in frappe.db.sql(
		"""select bto.sales_order, bt.item_code, bt.name, bt.status, bt.lot_no
		from `tabBatch Ticket Order` bto join `tabBatch Ticket` bt on bt.name = bto.parent
		where bto.sales_order in %(sos)s order by bt.creation""",
		{"sos": tuple(set(sales_orders))}, as_dict=True):
		out.setdefault((t.sales_order, t.item_code), []).append(t)
	return out


def flag_custom(row, tickets):
	"""An open Custom Color line with no lot yet needs a batch ticket (orange)."""
	row.batch_ticket = ", ".join(f"{t.name} ({t.status})" for t in tickets)
	ticket_lots = [t.lot_no for t in tickets if t.lot_no]
	if not row.lot and ticket_lots:
		row.lot = ", ".join(ticket_lots)
	row.needs_lot = int(row.item_group == CUSTOM_GROUP and row.docstatus < 2 and row.left_to_ship > 0
		and not row.lot)


def availability(row, stock):
	"""Like the workbook's Availability column: Shipped, In Stock if the lbs on hand cover what's left to ship,
	else Out of Stock. Cancelled lines stay blank."""
	if row.docstatus == 2:
		return ""
	if row.left_to_ship <= 0:
		return "Shipped"
	return "In Stock" if (stock.get(row.item_code) or 0) >= row.left_to_ship else "Out of Stock"


def _columns():
	return [
		{"fieldname": "transaction_date", "label": _("Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "sales_order", "label": _("SO #"), "fieldtype": "Link", "options": "Sales Order", "width": 90},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 190},
		{"fieldname": "po_no", "label": _("Customer PO"), "fieldtype": "Data", "width": 105},
		{"fieldname": "item_code", "label": _("Product Code"), "fieldtype": "Data", "options": "item_link", "width": 105},
		{"fieldname": "item_name", "label": _("Description"), "fieldtype": "Data", "width": 170},
		{"fieldname": "qty", "label": _("Qty (lbs)"), "fieldtype": "Float", "width": 85},
		{"fieldname": "left_to_ship", "label": _("Left to Ship (lbs)"), "fieldtype": "Float", "width": 110},
		{"fieldname": "rate", "label": _("Price ($/lb)"), "fieldtype": "Currency", "width": 90},
		{"fieldname": "amount", "label": _("Total"), "fieldtype": "Currency", "width": 95},
		{"fieldname": "delivery_date", "label": _("Requested Ship"), "fieldtype": "Date", "width": 105},
		{"fieldname": "days_open", "label": _("Days Open"), "fieldtype": "Int", "width": 80},
		{"fieldname": "availability", "label": _("Availability"), "fieldtype": "Data", "width": 105},
		{"fieldname": "lot", "label": _("Lot"), "fieldtype": "Data", "width": 110},
		{"fieldname": "batch_ticket", "label": _("Batch Ticket"), "fieldtype": "Data", "width": 150},
		{"fieldname": "ship_via", "label": _("Ship Via"), "fieldtype": "Data", "width": 110},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 105},
	]
