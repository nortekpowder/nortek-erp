"""Create a product from a code typed on a sales order line (Tom, Dec 8: new codes are entered by hand
and go into the item catalog)."""

import frappe
from frappe import _

from nortek_erp.nortek_product.code_parser import parse
from nortek_erp.nortek_product.item_hooks import default_group

STOCK_UOM = "lbs"


@frappe.whitelist(methods=["POST"])
def create_item(code, description=None):
	code = (code or "").strip().upper()
	if not code:
		frappe.throw(_("Enter a product code."))
	if len(code) > 140:
		frappe.throw(_("Product code is too long."))
	p = parse(code)
	if frappe.db.exists("Item", code):
		return {"item_code": frappe.db.get_value("Item", code, "name"), "created": False, **p.as_dict()}
	frappe.has_permission("Item", "create", throw=True)
	description = (description or "").strip() or code
	frappe.get_doc({
		"doctype": "Item", "item_code": code, "item_name": description[:140], "description": description,
		"item_group": default_group(code), "stock_uom": STOCK_UOM,
		# Patterned codes are powder we make and lot-track; other codes (fees, CUSTOM) aren't stocked.
		"is_stock_item": int(p.parsed), "has_batch_no": int(p.parsed), "include_item_in_manufacturing": 0,
	}).insert()
	return {"item_code": code, "created": True, **p.as_dict()}
