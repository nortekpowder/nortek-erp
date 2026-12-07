"""List and form layout tweaks Tom asked for, as property setters in code (never hand-edited)."""

from frappe.custom.doctype.property_setter.property_setter import make_property_setter


def apply():
	# Item list reads left to right: Item Code (ID), then Item Name, then Item Group (Tom, Dec 7).
	# The ID is the list's title column; the others follow in field order (item_name sits before item_group).
	make_property_setter("Item", None, "title_field", "item_code", "Data", for_doctype=True)
	make_property_setter("Item", "item_name", "in_list_view", "1", "Check")
	make_property_setter("Item", "item_group", "in_list_view", "1", "Check")
