"""Empty Lots (Tom, Dec 10): lots that reached 0 lb, waiting for someone to delete them."""

import frappe
from frappe import _


def execute(filters=None):
	rows = frappe.get_all("Batch", filters={"nortek_empty": 1, "disabled": 0},
		fields=["name as lot", "item", "item_name", "manufacturing_date", "modified as emptied_on", "nortek_lot_note"],
		order_by="modified desc")
	return [
		{"fieldname": "lot", "label": _("Lot"), "fieldtype": "Link", "options": "Batch", "width": 130},
		{"fieldname": "item", "label": _("Product Code"), "fieldtype": "Data", "options": "item_link", "width": 115},
		{"fieldname": "item_name", "label": _("Description"), "fieldtype": "Data", "width": 180},
		{"fieldname": "manufacturing_date", "label": _("Lot Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "nortek_lot_note", "label": _("Notes"), "fieldtype": "Data", "width": 260},
	], rows
