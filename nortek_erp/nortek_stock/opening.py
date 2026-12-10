"""Load the workbook's lots as opening stock (Tom, Dec 10).

Each lot becomes a Batch with its box breakdown and notes. Stock goes in through Stock
Reconciliation ("Opening Stock", $0 cost, since QuickBooks does the accounting). Re-running only updates
lot details: a lot that already has stock movements is never posted twice.
"""

import frappe
from frappe.utils import nowdate

from nortek_erp.nortek_stock.lots import NEW_BINS, UNASSIGNED, resolve_location

PARENT_BIN = "Main Warehouse"
CHUNK = 100
REMARK = "Opening stock from the workbook's Inventory tab"
LOT_FIELDS = ("manufacturing_date", "nortek_box_size", "nortek_full_boxes", "nortek_partial_lb",
	"nortek_lot_note")


def company():
	return frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name", limit=1)[0]


def ensure_bins(comp):
	abbr = frappe.db.get_value("Company", comp, "abbr")
	parent = f"{PARENT_BIN} - {abbr}"
	for name in (*NEW_BINS, UNASSIGNED):
		if not frappe.db.exists("Warehouse", {"warehouse_name": name, "company": comp}):
			frappe.get_doc({"doctype": "Warehouse", "warehouse_name": name, "company": comp, "is_group": 0,
				"parent_warehouse": parent if frappe.db.exists("Warehouse", parent) else None}).insert(
				ignore_permissions=True)
	return {w.warehouse_name.upper(): w.name for w in frappe.get_all("Warehouse",
		filters={"company": comp, "is_group": 0}, fields=["name", "warehouse_name"])}


def load_lots(records):
	res = {"created": 0, "updated": 0, "unchanged": 0, "errors": [], "posted": 0, "unassigned": 0}
	if not records:
		return res
	comp = company()
	bins = ensure_bins(comp)
	to_post = []
	for rec in records:
		lot = rec["batch_id"]
		try:
			notes = list(rec.get("notes") or [])
			places = []
			for p in rec["places"]:
				wh, exact = resolve_location(p["location"], bins)
				if wh == UNASSIGNED:
					wh = bins[UNASSIGNED]
					res["unassigned"] += 1
				if not exact:
					notes.append(f"Location on the workbook: {p['location'] or '(blank)'}")
				places.append((wh, p["qty"]))
			values = {
				"manufacturing_date": rec.get("manufacturing_date"),
				"nortek_box_size": rec.get("box_size"),
				"nortek_full_boxes": rec.get("full_boxes"),
				"nortek_partial_lb": round(rec.get("partial_lb") or 0, 3),
				"nortek_lot_note": "\n".join(dict.fromkeys(notes)) or None,
			}
			if frappe.db.exists("Batch", lot):
				doc = frappe.get_doc("Batch", lot)
				if doc.item != rec["item"]:
					raise frappe.ValidationError(f"lot already belongs to {doc.item}")
				if any(str(doc.get(k) or "") != str(v or "") for k, v in values.items()):
					doc.update(values)
					doc.save(ignore_permissions=True)
					res["updated"] += 1
				else:
					res["unchanged"] += 1
			else:
				doc = frappe.get_doc({"doctype": "Batch", "batch_id": lot, "item": rec["item"], **values})
				doc.insert(ignore_permissions=True)
				res["created"] += 1
			# Oldest lot first: ERPNext picks batches FIFO by creation, so date the lot by its lot number.
			if values["manufacturing_date"]:
				frappe.db.set_value("Batch", lot, "creation", f"{values['manufacturing_date']} 00:00:00",
					update_modified=False)
			if not frappe.db.exists("Serial and Batch Entry", {"batch_no": lot, "docstatus": 1}):
				to_post += [(rec["item"], wh, qty, lot) for wh, qty in places]
			frappe.db.commit()
		except Exception as e:
			frappe.db.rollback()
			res["errors"].append({"key": lot, "error": str(e)[:300]})
	for chunk in _chunks(to_post):
		try:
			_post(comp, chunk)
			res["posted"] += len(chunk)
			frappe.db.commit()
		except Exception as e:
			frappe.db.rollback()
			res["errors"].append({"key": f"opening stock for {chunk[0][0]} to {chunk[-1][0]}", "error": str(e)[:500]})
	return res


def _chunks(rows):
	"""About CHUNK rows per document, never splitting one product over two documents."""
	chunk = []
	for row in sorted(rows):
		if len(chunk) >= CHUNK and chunk[-1][0] != row[0]:
			yield chunk
			chunk = []
		chunk.append(row)
	if chunk:
		yield chunk


def _post(comp, rows):
	"""ERPNext only takes "Opening Stock" for a product and bin with no stock moves yet. Rows for one that already
	has some (a re-run, or stock added on dev) go in as a plain Stock Reconciliation for that lot."""
	moved = {(r.item_code, r.warehouse) for r in frappe.get_all("Stock Ledger Entry",
		filters={"is_cancelled": 0, "item_code": ("in", list({r[0] for r in rows}))},
		fields=["item_code", "warehouse"], distinct=True)}
	opening = [r for r in rows if (r[0], r[1]) not in moved]
	other = [r for r in rows if (r[0], r[1]) in moved]
	for purpose, part in (("Opening Stock", opening), ("Stock Reconciliation", other)):
		if part:
			_reconcile(comp, purpose, part)


def _difference_account(comp, purpose):
	adjustment = frappe.get_cached_value("Company", comp, "stock_adjustment_account")
	if purpose != "Opening Stock":
		return adjustment
	return frappe.db.get_value("Account", {"company": comp, "account_type": "Temporary", "is_group": 0}) or adjustment


def _reconcile(comp, purpose, rows):
	doc = frappe.get_doc({
		"doctype": "Stock Reconciliation", "company": comp, "purpose": purpose,
		"posting_date": nowdate(), "set_posting_time": 1, "remarks": REMARK,
		"expense_account": _difference_account(comp, purpose),
		"items": [{"item_code": item, "warehouse": wh, "qty": qty, "valuation_rate": 0,
			"allow_zero_valuation_rate": 1, "use_serial_batch_fields": 1, "batch_no": lot}
			for item, wh, qty, lot in rows],
	})
	doc.insert(ignore_permissions=True)
	doc.submit()
