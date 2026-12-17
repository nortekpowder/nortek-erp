"""Box counts on each lot, kept like the STOCK sheet (Tom, Dec 17): Qty = Box Size x Full Boxes + Partial.

In the sheet the boxes are typed in by hand as they ship. Here they move with the stock: whole boxes come off Full
Boxes, anything under a box comes off Partial, and a full box is opened when Partial runs short. If the counts
ever stop adding up to the lbs on hand (a hand edit, an odd move), they are rebuilt from the lbs.
"""

import frappe
from frappe.utils import flt

TOLERANCE = 0.01


def split(qty, box_size):
	"""lbs -> (full boxes, partial lb)."""
	qty, box = flt(qty, 3), flt(box_size)
	if box <= 0:
		return 0, max(qty, 0)
	full = int((qty + TOLERANCE) // box)
	return full, max(flt(qty - full * box, 3), 0)


def move(full, partial, box_size, change, new_qty):
	"""Apply a stock change in lbs (negative = out) to a lot's boxes. new_qty is the lot's lbs afterwards."""
	full, partial, box, change = int(full or 0), flt(partial), flt(box_size), flt(change, 3)
	if box > 0 and change < 0:
		out = -change
		whole = min(int((out + TOLERANCE) // box), max(full, 0))
		rest = flt(out - whole * box, 3)  # what's left comes off the partial (it can be bigger than a box)
		full -= whole
		if rest > partial + TOLERANCE and full > 0:
			full -= 1  # open a box
			partial += box
		partial = flt(partial - rest, 3)
	elif box > 0 and change > 0:
		whole = int((change + TOLERANCE) // box)
		full += whole
		partial = flt(partial + change - whole * box, 3)
	else:
		partial = flt(partial + change, 3)
	if full < 0 or partial < -TOLERANCE or abs(full * box + partial - flt(new_qty)) > TOLERANCE:
		return split(new_qty, box)
	return full, max(partial, 0)


def _bundle_changes(doc, sign):
	"""batch -> lbs in (+) or out (-) for this document's rows."""
	bundles = [r.serial_and_batch_bundle for r in doc.get("items", []) if r.get("serial_and_batch_bundle")]
	if doc.doctype == "Stock Entry" and doc.purpose in ("Material Transfer", "Material Transfer for Manufacture"):
		return {}  # moving shelves doesn't change the boxes
	changes = {}
	if bundles:
		for e in frappe.get_all("Serial and Batch Entry", filters={"parent": ("in", bundles)},
				fields=["batch_no", "qty"]):
			if e.batch_no:
				changes[e.batch_no] = changes.get(e.batch_no, 0) + sign * flt(e.qty)
	return changes


def track_boxes(doc, method=None):
	"""Delivery Note / Stock Entry submit and cancel. Stock Reconciliation sets counts itself (the loader)."""
	sign = -1 if method == "on_cancel" else 1
	for batch, change in _bundle_changes(doc, sign).items():
		if abs(change) < TOLERANCE:
			continue
		b = frappe.db.get_value("Batch", batch, ["batch_qty", "nortek_box_size", "nortek_full_boxes",
			"nortek_partial_lb"], as_dict=True)
		if not b:
			continue
		full, partial = move(b.nortek_full_boxes, b.nortek_partial_lb, b.nortek_box_size, change, b.batch_qty)
		frappe.db.set_value("Batch", batch, {"nortek_full_boxes": full, "nortek_partial_lb": partial},
			update_modified=False)
