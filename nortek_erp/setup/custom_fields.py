"""Custom fields owned by nortek_erp, created/updated on every migrate.

Kept in code so dev and prod match and changes are reviewed in git.
"""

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
			{"fieldname": "nortek_product_type", "label": "Nortek Product Type", "fieldtype": "Select",
			 "options": "\nStock\nBlanket\nCustom Stock\nDelete When Empty", "insert_after": "short_code",
			 "in_standard_filter": 1},
			{"fieldname": "digit_id", "label": "Digit ID", "fieldtype": "Data", "insert_after": "nortek_product_type",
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
		],
		"Contact": [
			{"fieldname": "digit_id", "label": "Digit ID", "fieldtype": "Data", "insert_after": "company_name",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
			{"fieldname": "nortek_source_key", "label": "Source Key", "fieldtype": "Data", "insert_after": "digit_id",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
		],
		"Address": [
			{"fieldname": "nortek_source_key", "label": "Source Key", "fieldtype": "Data", "insert_after": "address_type",
			 "unique": 1, "no_copy": 1, "read_only": 1, "hidden": 1},
		],
	}


def apply():
	create_custom_fields(get_custom_fields(), update=True)
