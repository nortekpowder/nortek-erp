"""The Order Desk workspace: dashboard tiles plus shortcuts (Tom, Dec 8). Rebuilt on every migrate so the
code stays the source of truth (no hand edits in the UI)."""

import json

import frappe

WORKSPACE = "Order Desk"
MODULE = "Nortek Selling"
M = "nortek_erp.nortek_selling.dashboard."
P = "nortek_erp.nortek_production.dashboard."
CARDS = [
	# label, method
	("Open Lines", M + "open_lines"),
	("Backlog (lbs)", M + "backlog_lbs"),
	("Backlog ($)", M + "backlog_dollars"),
	("Lines Older Than 14 Days", M + "aged_lines"),
	("Past Due Lines", M + "past_due_lines"),
	("Shipped This Month (lbs)", M + "shipped_lbs_this_month"),
	("Open Returns", M + "open_returns"),
	("Inventory (lbs)", M + "inventory_lbs"),
	("Empty Lots", M + "empty_lots"),
	("Batches in Production", P + "batches_in_production"),
	("Rush Batches", P + "rush_batches"),
	("Overdue Batches", P + "overdue_batches"),
]
# Only the dollar tile is money. New Number Cards pick up the default currency, which would show counts and
# pounds as "$ 0.00", so every other tile gets its currency cleared.
CURRENCY = {"Backlog ($)": "USD"}
SHORTCUTS = [
	# label, type, link_to, doc_view
	("New Sales Order", "DocType", "Sales Order", "New"),
	("Order Lines", "Report", "Order Lines", ""),
	("Order History", "Report", "Order History", ""),
	("Customers", "DocType", "Customer", "List"),
	("Products", "DocType", "Item", "List"),
	("Returns", "DocType", "Return Claim", "List"),
	("Inventory", "Report", "Inventory", ""),
	("Committed to Orders", "Report", "Committed to Orders", ""),
	("Lots", "DocType", "Batch", "List"),
	("Empty Lots", "Report", "Empty Lots", ""),
	("New Batch Ticket", "DocType", "Batch Ticket", "New"),
	("Production Board", "DocType", "Batch Ticket", "Kanban"),
	("Batch Tickets", "DocType", "Batch Ticket", "List"),
	("Shipments", "DocType", "Delivery Note", "List"),
	("Shipped Today", "Report", "Shipped Today", ""),
	("Shipping Settings", "DocType", "Nortek Shipping Settings", ""),
]


def apply():
	for label, method in CARDS:
		values = {"label": label, "type": "Custom", "method": method, "is_public": 1, "is_standard": 0,
			"show_full_number": 1}
		if frappe.db.exists("Number Card", label):
			doc = frappe.get_doc("Number Card", label)
			doc.update(values)
			doc.save(ignore_permissions=True)
		else:
			doc = frappe.get_doc({"doctype": "Number Card", "name": label, **values}).insert(ignore_permissions=True)
		doc.db_set("currency", CURRENCY.get(label), update_modified=False)

	content = [{"id": "nortek-h1", "type": "header", "data": {"text": "<span class=\"h4\"><b>Order Desk</b></span>", "col": 12}}]
	content += [{"id": f"nortek-c{i}", "type": "number_card", "data": {"number_card_name": label, "col": 3}}
		for i, (label, _) in enumerate(CARDS)]
	content += [{"id": "nortek-h2", "type": "header", "data": {"text": "<span class=\"h4\"><b>Go to</b></span>", "col": 12}}]
	content += [{"id": f"nortek-s{i}", "type": "shortcut", "data": {"shortcut_name": label, "col": 3}}
		for i, (label, *_) in enumerate(SHORTCUTS)]
	values = {
		"label": WORKSPACE, "title": WORKSPACE, "module": MODULE, "public": 1, "icon": "sell",
		"content": json.dumps(content),
		"number_cards": [{"number_card_name": label, "label": label} for label, _ in CARDS],
		"shortcuts": [{"label": label, "type": t, "link_to": link, "doc_view": view,
			**({"kanban_board": "Production Board"} if view == "Kanban" else {})}
			for label, t, link, view in SHORTCUTS],
	}
	if frappe.db.exists("Workspace", WORKSPACE):
		ws = frappe.get_doc("Workspace", WORKSPACE)
		ws.set("number_cards", [])
		ws.set("shortcuts", [])
		ws.update(values)
		ws.save(ignore_permissions=True)
	else:
		frappe.get_doc({"doctype": "Workspace", "name": WORKSPACE, **values}).insert(ignore_permissions=True)
