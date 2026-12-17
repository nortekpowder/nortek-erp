"""Committed to Orders (Tom, Dec 10): per product, lb on hand, lb on open orders not yet shipped, lb available."""

import frappe
from frappe import _


def execute(filters=None):
	f = frappe._dict(filters or {})
	return _columns(), stock_position(f.item_code, f.item_group, f.short_only)


def stock_position(item_code=None, item_group=None, short_only=False):
	conds, values = ["i.is_stock_item = 1", "i.disabled = 0"], {}
	if item_code:
		conds.append("i.name = %(item_code)s")
		values["item_code"] = item_code
	if item_group:
		conds.append("i.item_group = %(item_group)s")
		values["item_group"] = item_group
	rows = frappe.db.sql(
		f"""
		select i.name as item_code, i.item_name, i.item_group,
			ifnull(sum(b.actual_qty), 0) as on_hand, ifnull(sum(b.reserved_qty), 0) as on_orders,
			(select count(*) from `tabBatch` bt where bt.item = i.name and bt.disabled = 0
				and ifnull(bt.batch_qty, 0) > 0) as lots
		from `tabItem` i left join `tabBin` b on b.item_code = i.name
		where {" and ".join(conds)}
		group by i.name
		having on_hand != 0 or on_orders != 0
		order by i.name
		""",
		values,
		as_dict=True,
	)
	for r in rows:
		r.available = r.on_hand - r.on_orders
	if short_only:
		rows = [r for r in rows if r.available < 0]
	return rows


def on_hand(item_codes):
	"""lb on hand per product, for the In Stock / Out of Stock flag on order lines."""
	if not item_codes:
		return {}
	return dict(frappe.db.sql(
		"select item_code, sum(actual_qty) from `tabBin` where item_code in %s group by item_code",
		(tuple(set(item_codes)),),
	))


def _columns():
	return [
		{"fieldname": "item_code", "label": _("Product Code"), "fieldtype": "Data", "options": "item_link", "width": 115},
		{"fieldname": "item_name", "label": _("Description"), "fieldtype": "Data", "width": 190},
		{"fieldname": "item_group", "label": _("Group"), "fieldtype": "Link", "options": "Item Group", "width": 110},
		{"fieldname": "on_hand", "label": _("On Hand (lbs)"), "fieldtype": "Float", "width": 110},
		{"fieldname": "on_orders", "label": _("On Open Orders (lbs)"), "fieldtype": "Float", "width": 140},
		{"fieldname": "available", "label": _("Available (lbs)"), "fieldtype": "Float", "width": 115},
		{"fieldname": "lots", "label": _("Lots"), "fieldtype": "Int", "width": 60},
	]
