"""Reference records Nortek needs on every site (idempotent)."""

import frappe

ITEM_GROUPS = ["Stock Color", "Custom Color", "Raw Material", "Fee/Misc", "Other"]


def apply():
	root = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ["in", ["", None]]}, "name")
	for name in ITEM_GROUPS:
		if root and not frappe.db.exists("Item Group", name):
			frappe.get_doc(
				{"doctype": "Item Group", "item_group_name": name, "parent_item_group": root, "is_group": 0}
			).insert(ignore_permissions=True)
