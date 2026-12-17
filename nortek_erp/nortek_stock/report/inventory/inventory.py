"""Inventory: one row per lot, laid out like the STOCK tab of Nortek's inventory file (Tom, Dec 17).

Code, Description, Lot No, Qty Stock, Box Size, Full Box, Partial, Shelf Location, Customer, Notes.
Qty Stock is the lbs on hand. The box counts live on the lot and move with the stock (nortek_stock/boxes.py).
"""

import frappe
from frappe import _

from nortek_erp.nortek_stock.opening import lot_balances

RESERVED = "Reserved For: "


def execute(filters=None):
	f = frappe._dict(filters or {})
	balances = [(lot, wh, qty) for (lot, wh), qty in lot_balances().items() if qty > 0.0005]
	lots = {b.name: b for b in frappe.get_all("Batch", filters={"name": ("in", list({b[0] for b in balances}) or [""])},
		fields=["name", "item", "nortek_box_size", "nortek_full_boxes", "nortek_partial_lb", "nortek_lot_note",
			"manufacturing_date"])}
	names = dict(frappe.get_all("Item", filters={"name": ("in", list({l.item for l in lots.values()}) or [""])},
		fields=["name", "item_name"], as_list=True))
	shelves = dict(frappe.get_all("Warehouse", fields=["name", "warehouse_name"], as_list=True))
	rows, seen = [], set()
	for lot, wh, qty in balances:
		b = lots.get(lot)
		if not b:
			continue
		customer, notes = split_note(b.nortek_lot_note)
		first = lot not in seen  # a lot on two shelves shows its boxes once
		seen.add(lot)
		rows.append(frappe._dict(item_code=b.item, item_name=names.get(b.item), lot=lot, qty=qty,
			box_size=b.nortek_box_size, full_boxes=b.nortek_full_boxes if first else None,
			partial_lb=b.nortek_partial_lb if first else None, shelf=shelves.get(wh, wh), warehouse=wh,
			customer=customer, notes=notes, made=b.manufacturing_date))
	if f.item_code:
		rows = [r for r in rows if r.item_code == f.item_code]
	if f.warehouse:
		rows = [r for r in rows if r.warehouse == f.warehouse]
	if f.search:
		q = f.search.strip().lower()
		rows = [r for r in rows if any(q in str(r.get(k) or "").lower()
			for k in ("item_code", "item_name", "lot", "shelf", "customer", "notes"))]
	rows.sort(key=lambda r: (r.item_code or "", str(r.made or ""), r.lot))
	return _columns(), rows


def split_note(note):
	"""The lot note keeps "Reserved For: X" lines (the sheet's CUSTOMER column) apart from other notes."""
	customer, other = [], []
	for line in (note or "").splitlines():
		(customer if line.startswith(RESERVED) else other).append(line[len(RESERVED):] if line.startswith(RESERVED)
			else line)
	return ", ".join(customer), "; ".join(l for l in other if l.strip())


def _columns():
	return [
		{"fieldname": "item_code", "label": _("Code"), "fieldtype": "Data", "options": "item_link", "width": 100},
		{"fieldname": "item_name", "label": _("Description"), "fieldtype": "Data", "width": 180},
		{"fieldname": "lot", "label": _("Lot No"), "fieldtype": "Link", "options": "Batch", "width": 120},
		{"fieldname": "qty", "label": _("Qty Stock"), "fieldtype": "Float", "precision": 1, "width": 95},
		{"fieldname": "box_size", "label": _("Box Size"), "fieldtype": "Float", "precision": 0, "width": 80},
		{"fieldname": "full_boxes", "label": _("Full Box"), "fieldtype": "Int", "width": 75},
		{"fieldname": "partial_lb", "label": _("Partial"), "fieldtype": "Float", "precision": 1, "width": 75},
		{"fieldname": "shelf", "label": _("Shelf Location"), "fieldtype": "Data", "width": 120},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Data", "width": 140},
		{"fieldname": "notes", "label": _("Notes"), "fieldtype": "Data", "width": 220},
	]
