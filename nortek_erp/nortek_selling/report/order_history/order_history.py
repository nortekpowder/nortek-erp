"""Order history by customer or by product (Tom, Dec 8): SO #, date, lot, quantity and price per line.

Lots come from the submitted Delivery Notes against each line (the batch field or the serial/batch
bundle) and, for orders loaded from the workbook, from the Shipment Log.
"""

import frappe
from frappe import _

MAX_ROWS = 5000


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = _lines(filters)
	lots = _lots([r.so_detail for r in rows])
	if filters.lot:
		wanted = filters.lot.strip().upper()
		rows = [r for r in rows if any(wanted in l.upper() for l in lots.get(r.so_detail, []))]
	for r in rows:
		r.lot = ", ".join(sorted(lots.get(r.so_detail, [])))
	return _columns(), rows


def _columns():
	return [
		{"fieldname": "transaction_date", "label": _("Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "sales_order", "label": _("SO #"), "fieldtype": "Link", "options": "Sales Order", "width": 90},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 200},
		{"fieldname": "po_no", "label": _("Customer PO"), "fieldtype": "Data", "width": 110},
		{"fieldname": "item_code", "label": _("Product Code"), "fieldtype": "Data", "options": "item_link", "width": 110},
		{"fieldname": "item_name", "label": _("Description"), "fieldtype": "Data", "width": 180},
		{"fieldname": "lot", "label": _("Lot"), "fieldtype": "Data", "width": 120},
		{"fieldname": "qty", "label": _("Qty (lbs)"), "fieldtype": "Float", "width": 90},
		{"fieldname": "rate", "label": _("Price ($/lb)"), "fieldtype": "Currency", "width": 95},
		{"fieldname": "amount", "label": _("Total"), "fieldtype": "Currency", "width": 100},
		{"fieldname": "delivered_qty", "label": _("Shipped (lbs)"), "fieldtype": "Float", "width": 100},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 110},
	]


def _lines(f):
	conds, values = ["so.docstatus = 1"], {}
	for field, col in (("customer", "so.customer"), ("item_code", "soi.item_code"), ("sales_order", "so.name")):
		if f.get(field):
			conds.append(f"{col} = %({field})s")
			values[field] = f.get(field)
	if f.from_date:
		conds.append("so.transaction_date >= %(from_date)s")
		values["from_date"] = f.from_date
	if f.to_date:
		conds.append("so.transaction_date <= %(to_date)s")
		values["to_date"] = f.to_date
	if f.po_no:
		conds.append("so.po_no like %(po_no)s")
		values["po_no"] = f"%{f.po_no.strip()}%"
	return frappe.db.sql(
		f"""
		select so.transaction_date, so.name as sales_order, so.customer, so.po_no, soi.item_code, soi.item_name,
			soi.qty, soi.rate, soi.amount, soi.delivered_qty, so.status, soi.name as so_detail
		from `tabSales Order Item` soi
		join `tabSales Order` so on so.name = soi.parent
		where {" and ".join(conds)}
		order by so.transaction_date desc, so.name desc, soi.idx
		limit {MAX_ROWS}
		""",
		values,
		as_dict=True,
	)


def _lots(so_details):
	"""so_detail -> set of lot numbers shipped against it."""
	out = {}
	if not so_details:
		return out
	rows = frappe.db.sql(
		"""
		select dni.so_detail, dni.batch_no as lot from `tabDelivery Note Item` dni
		where dni.docstatus = 1 and dni.so_detail in %(ids)s and ifnull(dni.batch_no, '') != ''
		union
		select dni.so_detail, sbe.batch_no as lot from `tabDelivery Note Item` dni
		join `tabSerial and Batch Entry` sbe on sbe.parent = dni.serial_and_batch_bundle
		where dni.docstatus = 1 and dni.so_detail in %(ids)s and ifnull(sbe.batch_no, '') != ''
		union
		select sl.so_detail, sl.lot_no as lot from `tabShipment Log` sl
		where sl.so_detail in %(ids)s and ifnull(sl.lot_no, '') != ''
		""",
		{"ids": tuple(so_details)},
		as_dict=True,
	)
	for r in rows:
		out.setdefault(r.so_detail, set()).add(r.lot)
	return out
