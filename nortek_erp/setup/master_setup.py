"""Reference records Nortek needs on every site (idempotent)."""

import frappe

ROOT_ITEM_GROUP = "All Item Groups"
ITEM_GROUPS = ["Stock Color", "Custom Color", "Raw Material", "Fee/Misc", "Other"]


def apply():
	if not frappe.db.exists("Item Group", ROOT_ITEM_GROUP):
		# Fresh sites (before the setup wizard) have no item group tree yet.
		frappe.get_doc({"doctype": "Item Group", "item_group_name": ROOT_ITEM_GROUP, "is_group": 1}).insert(
			ignore_permissions=True
		)
	for name in ITEM_GROUPS:
		if not frappe.db.exists("Item Group", name):
			frappe.get_doc(
				{"doctype": "Item Group", "item_group_name": name, "parent_item_group": ROOT_ITEM_GROUP,
				 "is_group": 0}
			).insert(ignore_permissions=True)
