"""Reference records Nortek needs on every site (idempotent).

Fresh sites (before the setup wizard, e.g. CI) have none of the ERPNext trees, so roots are created
when missing.
"""

import frappe

ROOT_ITEM_GROUP = "All Item Groups"
ITEM_GROUPS = ["Stock Color", "Custom Color", "Raw Material", "Fee/Misc", "Other"]

# doctype, name field, parent field, root, leaf names Nortek loads into
TREES = [
	("Item Group", "item_group_name", "parent_item_group", ROOT_ITEM_GROUP, ITEM_GROUPS),
	("Customer Group", "customer_group_name", "parent_customer_group", "All Customer Groups", ["Commercial"]),
	("Territory", "territory_name", "parent_territory", "All Territories", []),
	("Sales Person", "sales_person_name", "parent_sales_person", "Sales Team", []),
]


def apply():
	for doctype, name_field, parent_field, root, leaves in TREES:
		if not frappe.db.exists(doctype, root):
			frappe.get_doc({"doctype": doctype, name_field: root, "is_group": 1}).insert(ignore_permissions=True)
		for name in leaves:
			if not frappe.db.exists(doctype, name):
				frappe.get_doc({"doctype": doctype, name_field: name, parent_field: root, "is_group": 0}).insert(
					ignore_permissions=True
				)
