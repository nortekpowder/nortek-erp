"""Production board (Tom, Dec 15): a Kanban board over Batch Ticket status with a column per step.
Cards show the lot, rush, due date and days since mixing. Rebuilt on every migrate."""

import json

import frappe

BOARD = "Production Board"
COLUMNS = [("Planned", "Gray"), ("Mixing", "Blue"), ("QC", "Orange"), ("Extruding", "Purple"),
	("Grinding", "Yellow"), ("Complete", "Green")]
LABELS = {"item_name": "Product", "lot_no": "Lot", "rush": "Rush", "due_date": "Due",
	"days_since_mixing": "Days Since Mixing", "planned_qty": "Planned lbs"}
CARD_FIELDS = list(LABELS)


def apply():
	values = {
		"kanban_board_name": BOARD, "reference_doctype": "Batch Ticket", "field_name": "status", "private": 0,
		"show_labels": 1, "fields": json.dumps(CARD_FIELDS), "use_kanban_v2": 1, "title_field": "item_code",
		"card_fields": [{"fieldname": f, "label": LABELS[f]} for f in CARD_FIELDS],
		"columns": [{"column_name": c, "status": "Active", "indicator": color} for c, color in COLUMNS],
	}
	if frappe.db.exists("Kanban Board", BOARD):
		doc = frappe.get_doc("Kanban Board", BOARD)
		doc.set("columns", [])
		doc.set("card_fields", [])
		doc.update(values)
		doc.save(ignore_permissions=True)
	else:
		frappe.get_doc({"doctype": "Kanban Board", **values}).insert(ignore_permissions=True)
