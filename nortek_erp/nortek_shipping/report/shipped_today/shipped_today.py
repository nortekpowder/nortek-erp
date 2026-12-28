"""Shipped Today (Tom, Dec 22): one row per product line shipped, like the workbook's Shipments tab.
Defaults to today; pick other dates to look back,
including shipments from before the ERP (Shipment Log, loaded from the workbook). Freight is the cost only and shows once per shipment."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def columns():
	return [
		{"fieldname": "ship_date", "label": _("Ship Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "sales_order", "label": _("SO #"), "fieldtype": "Link", "options": "Sales Order", "width": 90},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 200},
		{"fieldname": "item_code", "label": _("Product Code"), "fieldtype": "Data", "options": "item_link", "width": 110},
		{"fieldname": "item_name", "label": _("Description"), "fieldtype": "Data", "width": 170},
		{"fieldname": "lot", "label": _("Lot No"), "fieldtype": "Data", "width": 115},
		{"fieldname": "qty", "label": _("Qty (lb)"), "fieldtype": "Float", "precision": 1, "width": 90},
		{"fieldname": "rate", "label": _("Price ($/lb)"), "fieldtype": "Currency", "width": 95},
		{"fieldname": "ship_via", "label": _("Ship Method"), "fieldtype": "Data", "width": 130},
		{"fieldname": "tracking_no", "label": _("Tracking #"), "fieldtype": "Data", "width": 150},
		{"fieldname": "bol_no", "label": _("BOL #"), "fieldtype": "Data", "width": 95},
		{"fieldname": "delivery_note", "label": _("Shipment"), "fieldtype": "Link", "options": "Delivery Note", "width": 120},
		{"fieldname": "freight_cost", "label": _("Freight Cost"), "fieldtype": "Currency", "width": 100},
		{"fieldname": "notes", "label": _("Notes"), "fieldtype": "Data", "width": 180},
		{"fieldname": "amount", "label": _("Line Total"), "fieldtype": "Currency", "width": 100},
	]


def get_rows(from_date, to_date, customer=None):
	cond, args = "", {"from": getdate(from_date), "to": getdate(to_date)}
	if customer:
		cond, args["customer"] = " and dn.customer = %(customer)s", customer
	lines = frappe.db.sql(f"""
		select coalesce(dn.nortek_ship_date, dn.posting_date) as ship_date, dni.against_sales_order as sales_order,
			dn.customer, dni.item_code, dni.item_name, dni.batch_no as lot, dni.stock_qty as qty, dni.rate,
			dn.nortek_ship_via as ship_via, dn.nortek_tracking_no as tracking_no, dn.nortek_bol_no as bol_no,
			dn.name as delivery_note, dn.nortek_freight_cost as freight_cost, dn.nortek_bol_notes as notes,
			dni.amount
		from `tabDelivery Note` dn join `tabDelivery Note Item` dni on dni.parent = dn.name
		where dn.docstatus = 1 and dn.is_return = 0
			and coalesce(dn.nortek_ship_date, dn.posting_date) between %(from)s and %(to)s{cond}
		order by ship_date, dn.nortek_bol_no, dn.name, dni.idx""", args, as_dict=True)
	# Shipments from before the ERP (the workbook's Shipments tab, loaded as Shipment Log).
	lines += frappe.db.sql(f"""
		select sl.ship_date, sl.sales_order, coalesce(sl.customer, sl.customer_name) as customer, sl.item_code,
			sl.item_name, sl.lot_no as lot, sl.qty, sl.rate, sl.ship_method as ship_via, sl.tracking_no,
			sl.bol_no, null as delivery_note, sl.freight_cost, sl.notes, sl.amount,
			coalesce(sl.bol_no, concat(sl.ship_date, '|', coalesce(sl.sales_order, sl.customer_name, ''))) as shipment_key
		from `tabShipment Log` sl
		where sl.ship_date between %(from)s and %(to)s{cond.replace("dn.customer", "sl.customer")}
		order by sl.ship_date, sl.bol_no, sl.name""", args, as_dict=True)
	for r in lines:
		r.setdefault("shipment_key", r.delivery_note)
	lines.sort(key=lambda r: (str(r.ship_date), r.bol_no or "", r.shipment_key or ""))
	seen = set()
	for r in lines:
		if r.shipment_key in seen:
			r.freight_cost = None  # once per shipment
		seen.add(r.shipment_key)
	return lines


def summary(rows):
	shipments = {r.get("shipment_key") or r.delivery_note for r in rows}
	return {
		"shipments": len(shipments),
		"lbs": flt(sum(flt(r.qty) for r in rows), 1),
		"amount": flt(sum(flt(r.amount) for r in rows), 2),
		"freight": flt(sum(flt(r.freight_cost) for r in rows), 2),
		"no_tracking": len({r.get("shipment_key") or r.delivery_note for r in rows if not r.tracking_no}),
	}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	from_date = filters.from_date or nowdate()
	rows = get_rows(from_date, filters.to_date or from_date, filters.customer)
	s = summary(rows)
	report_summary = [
		{"label": _("Shipments"), "value": s["shipments"], "datatype": "Int", "indicator": "Blue"},
		{"label": _("Lbs Shipped"), "value": s["lbs"], "datatype": "Float", "indicator": "Green"},
		{"label": _("Line Total"), "value": s["amount"], "datatype": "Currency", "indicator": "Green"},
		{"label": _("Freight Cost"), "value": s["freight"], "datatype": "Currency", "indicator": "Gray"},
		{"label": _("Without Tracking #"), "value": s["no_tracking"], "datatype": "Int",
		 "indicator": "Orange" if s["no_tracking"] else "Gray"},
	]
	return columns(), rows, None, None, report_summary
