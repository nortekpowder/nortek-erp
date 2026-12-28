"""Custom fields owned by nortek_erp, created/updated on every migrate.

Kept in code so dev and prod match and changes are reviewed in git.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from nortek_erp.nortek_product.code_parser import CHEMISTRY, COLOR, SURFACE


def _options(values):
	return "\n" + "\n".join(dict.fromkeys(values))


def get_custom_fields():
	ro = {"read_only": 1, "no_copy": 1}
	return {
		"Item": [
			{"fieldname": "nortek_code_section", "label": "Product Code", "fieldtype": "Section Break",
			 "insert_after": "description", "collapsible": 0},
			{"fieldname": "chemistry", "label": "Chemistry", "fieldtype": "Select",
			 "options": _options(CHEMISTRY.values()), "insert_after": "nortek_code_section",
			 "in_standard_filter": 1, "in_list_view": 1, "search_index": 1, **ro},
			{"fieldname": "surface", "label": "Surface", "fieldtype": "Select",
			 "options": _options(SURFACE.values()), "insert_after": "chemistry",
			 "in_standard_filter": 1, "in_list_view": 1, "search_index": 1, **ro},
			{"fieldname": "color_family", "label": "Color Family", "fieldtype": "Select",
			 "options": _options(COLOR.values()), "insert_after": "surface",
			 "in_standard_filter": 1, "in_list_view": 1, "search_index": 1, **ro},
			{"fieldname": "nortek_code_col", "fieldtype": "Column Break", "insert_after": "color_family"},
			{"fieldname": "gloss_nominal", "label": "Gloss", "fieldtype": "Int",
			 "insert_after": "nortek_code_col", "in_standard_filter": 1, "search_index": 1, **ro},
			{"fieldname": "gloss_min", "label": "Gloss Min", "fieldtype": "Int", "insert_after": "gloss_nominal", **ro},
			{"fieldname": "gloss_max", "label": "Gloss Max", "fieldtype": "Int", "insert_after": "gloss_min",
			 "description": "Blank means no upper limit (gloss digit 9 = 95+).", **ro},
			{"fieldname": "nortek_code_col2", "fieldtype": "Column Break", "insert_after": "gloss_max"},
			{"fieldname": "match_number", "label": "Match Number", "fieldtype": "Int",
			 "insert_after": "nortek_code_col2", **ro},
			{"fieldname": "code_parsed", "label": "Code Follows Pattern", "fieldtype": "Check",
			 "insert_after": "match_number", "in_standard_filter": 1, **ro},
			{"fieldname": "short_code", "label": "Short Code", "fieldtype": "Data", "insert_after": "code_parsed",
			 "search_index": 1, "in_standard_filter": 1, "description": "Color short code from the stock list, e.g. A004."},
			{"fieldname": "digit_id", "label": "Digit ID", "fieldtype": "Data", "insert_after": "short_code",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
		],
		"Customer": [
			{"fieldname": "digit_id", "label": "Digit ID", "fieldtype": "Data", "insert_after": "customer_group",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
			{"fieldname": "preferred_ship_via", "label": "Preferred Ship Via", "fieldtype": "Data",
			 "insert_after": "digit_id"},
			# Tom (Dec 8): past-due accounts get a warning on new sales orders, not a block.
			{"fieldname": "nortek_past_due", "label": "Past Due Account", "fieldtype": "Check",
			 "insert_after": "preferred_ship_via", "in_standard_filter": 1, "bold": 1,
			 "description": "Shows a warning when a sales order is created for this customer."},
			{"fieldname": "nortek_past_due_note", "label": "Past Due Note", "fieldtype": "Small Text",
			 "insert_after": "nortek_past_due", "depends_on": "nortek_past_due"},
		],
		"Sales Order": [
			# Tom (Dec 8): ship via comes from the customer profile and fills in when an order is started.
			{"fieldname": "nortek_ship_via", "label": "Ship Via", "fieldtype": "Data", "insert_after": "po_date",
			 "fetch_from": "customer.preferred_ship_via", "fetch_if_empty": 1, "in_standard_filter": 1},
			# Phase 6: orders loaded from the workbook keep its numbers; shipped lbs come from its Shipments tab.
			{"fieldname": "nortek_history", "label": "Loaded from Workbook", "fieldtype": "Check",
			 "insert_after": "nortek_ship_via", "read_only": 1, "no_copy": 1, "in_standard_filter": 1},
		],
		# Tom (Dec 17): each order line can be sent to production; the line keeps its batch ticket.
		"Sales Order Item": [
			{"fieldname": "nortek_batch_ticket", "label": "Batch Ticket", "fieldtype": "Link",
			 "options": "Batch Ticket", "insert_after": "delivery_date", "read_only": 1, "allow_on_submit": 1,
			 "no_copy": 1, "in_list_view": 1, "columns": 1},
			{"fieldname": "nortek_line_note", "label": "Line Note", "fieldtype": "Small Text",
			 "insert_after": "nortek_batch_ticket", "allow_on_submit": 1},
		],
		# Shipping (Tom, Dec 22): BOL number SO#-N, BOL details, tracking # and freight cost. Everything but the
		# BOL number can be edited after shipping; tracking and freight are optional, freight is cost only.
		"Delivery Note": [
			{"fieldname": "nortek_shipping_section", "label": "Shipping", "fieldtype": "Section Break",
			 "insert_after": "return_against"},
			{"fieldname": "nortek_bol_no", "label": "BOL #", "fieldtype": "Data", "insert_after": "nortek_shipping_section",
			 "read_only": 1, "no_copy": 1, "in_list_view": 1, "in_standard_filter": 1, "search_index": 1, "bold": 1},
			{"fieldname": "nortek_ship_via", "label": "Ship Via", "fieldtype": "Data", "insert_after": "nortek_bol_no",
			 "allow_on_submit": 1, "in_standard_filter": 1},
			{"fieldname": "nortek_ship_date", "label": "Ship Date (on BOL)", "fieldtype": "Date",
			 "insert_after": "nortek_ship_via", "allow_on_submit": 1, "no_copy": 1},
			{"fieldname": "nortek_est_delivery", "label": "Est. Delivery", "fieldtype": "Date",
			 "insert_after": "nortek_ship_date", "allow_on_submit": 1, "no_copy": 1},
			{"fieldname": "nortek_shipping_col", "fieldtype": "Column Break", "insert_after": "nortek_est_delivery"},
			{"fieldname": "nortek_tracking_no", "label": "Tracking #", "fieldtype": "Data",
			 "insert_after": "nortek_shipping_col", "allow_on_submit": 1, "no_copy": 1, "in_standard_filter": 1,
			 "search_index": 1, "description": "Optional. Can be added after the shipment is marked shipped."},
			{"fieldname": "nortek_freight_cost", "label": "Freight Cost", "fieldtype": "Currency",
			 "insert_after": "nortek_tracking_no", "allow_on_submit": 1, "no_copy": 1,
			 "description": "What the carrier charges us. The shipping team does the markup."},
			{"fieldname": "nortek_gross_weight", "label": "Gross Weight (skids only, lb)", "fieldtype": "Float", "default": "50",
			 "insert_after": "nortek_freight_cost", "allow_on_submit": 1, "no_copy": 1},
			{"fieldname": "nortek_bol_notes", "label": "BOL Notes", "fieldtype": "Small Text",
			 "insert_after": "nortek_gross_weight", "allow_on_submit": 1, "no_copy": 1},
		],
		"Delivery Note Item": [
			{"fieldname": "nortek_box_size", "label": "Pkg Size (lb)", "fieldtype": "Float", "insert_after": "batch_no",
			 "allow_on_submit": 1, "description": "Box size printed on the BOL. Filled in from the lot."},
			{"fieldname": "nortek_boxes", "label": "Boxes", "fieldtype": "Int", "insert_after": "nortek_box_size",
			 "allow_on_submit": 1, "in_list_view": 1, "columns": 1,
			 "description": "Box count printed on the BOL. Filled in from the lbs and the box size."},
		],
		"Contact": [
			{"fieldname": "digit_id", "label": "Digit ID", "fieldtype": "Data", "insert_after": "company_name",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
			{"fieldname": "nortek_source_key", "label": "Source Key", "fieldtype": "Data", "insert_after": "digit_id",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
		],
		# Lots (Tom, Dec 10): box breakdown and notes from the workbook's Inventory tab ("Reserved For" goes in
		# the notes) and the empty-lot flag.
		"Batch": [
			{"fieldname": "nortek_lot_section", "label": "Nortek Lot", "fieldtype": "Section Break",
			 "insert_after": "batch_qty"},
			{"fieldname": "nortek_box_size", "label": "Box Size (lb)", "fieldtype": "Float",
			 "insert_after": "nortek_lot_section"},
			{"fieldname": "nortek_full_boxes", "label": "Full Boxes", "fieldtype": "Int", "insert_after": "nortek_box_size"},
			{"fieldname": "nortek_partial_lb", "label": "Partial (lb)", "fieldtype": "Float",
			 "insert_after": "nortek_full_boxes"},
			{"fieldname": "nortek_lot_col", "fieldtype": "Column Break", "insert_after": "nortek_partial_lb"},
			{"fieldname": "nortek_empty", "label": "Empty", "fieldtype": "Check", "insert_after": "nortek_lot_col",
			 "read_only": 1, "no_copy": 1, "in_standard_filter": 1,
			 "description": "Set when the lot reaches 0 lb. Delete it from the Empty Lots report."},
			{"fieldname": "nortek_lot_note", "label": "Lot Notes", "fieldtype": "Small Text",
			 "insert_after": "nortek_empty"},
		],
		"Address": [
			{"fieldname": "nortek_source_key", "label": "Source Key", "fieldtype": "Data", "insert_after": "address_type",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
		],
	}


# Fields that used to ship and were dropped. Tom (Dec 10): product types (Stock / Blanket / Custom Stock /
# Delete When Empty) came from an old audit project and are dropped completely.
REMOVED = [("Item", "nortek_product_type")]


def apply():
	create_custom_fields(get_custom_fields(), update=True)
	for dt, fieldname in REMOVED:
		name = frappe.db.get_value("Custom Field", {"dt": dt, "fieldname": fieldname})
		if name:
			frappe.delete_doc("Custom Field", name, ignore_permissions=True)
