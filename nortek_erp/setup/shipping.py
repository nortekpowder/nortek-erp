"""Shipping setup (Phase 5, Tom Dec 22): the BOL and packing slip print formats and the shipment form tweaks.
Rebuilt on every migrate from the HTML files in nortek_shipping/print_formats, so git stays the source of truth."""

import os

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

MODULE = "Nortek Shipping"
FORMATS = {
	# print format name -> html file
	"Nortek BOL": "bol.html",
	"Nortek Packing Slip": "packing_slip.html",
}
HERE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "nortek_shipping", "print_formats")


def html(file_name):
	with open(os.path.join(HERE, file_name)) as f:
		return f.read()


def apply():
	for name, file_name in FORMATS.items():
		values = {"doc_type": "Delivery Note", "module": MODULE, "standard": "No", "custom_format": 1,
			"print_format_type": "Jinja", "html": html(file_name), "disabled": 0, "raw_printing": 0,
			"margin_top": 10, "margin_bottom": 10, "margin_left": 10, "margin_right": 10}
		if frappe.db.exists("Print Format", name):
			doc = frappe.get_doc("Print Format", name)
			doc.update(values)
			doc.save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "Print Format", "name": name, **values}).insert(ignore_permissions=True)
	make_property_setter("Delivery Note", None, "default_print_format", "Nortek BOL", "Data", for_doctype=True)
	# The lot shows in the shipment's line table so it can be checked and changed before shipping.
	make_property_setter("Delivery Note Item", "batch_no", "in_list_view", 1, "Check")
	make_property_setter("Delivery Note Item", "batch_no", "columns", 2, "Int")
	make_property_setter("Delivery Note Item", "warehouse", "label", "Shelf Location", "Data")
	make_property_setter("Delivery Note", "posting_date", "label", "Shipped On", "Data")
