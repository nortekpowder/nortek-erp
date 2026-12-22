"""Shipping from stock (Phase 5, Tom Dec 22).

A shipment is an ERPNext Delivery Note. On top of it:
- BOL number like the workbook: the order number plus a running count, SO2932-1, SO2932-2, ... A redo (amend)
  keeps its number.
- Lots: each line gets the oldest lot with stock (a custom line gets its batch ticket's lot first). The lot and
  shelf can be changed before shipping; a line bigger than one lot is split over the next lots. Boxes come off the
  lot when it ships (nortek_stock/boxes.py).
- BOL details (ship via, ship date, est. delivery, gross weight, notes), tracking # and freight cost can all be
  edited after shipping. Tracking and freight are optional; freight is the cost only (the shipping team marks up).
- Every saved BOL PDF is kept on the shipment as SO2932-1-v1.pdf, -v2, ...
"""

import math
import re

import frappe
from frappe.utils import cint, flt

TOLERANCE = 0.001
BOL_FORMAT = "Nortek BOL"


# ---- BOL number -------------------------------------------------------------------------------------------------

def next_bol_number(sales_order, existing):
	"""SO2932 + ["SO2932-1", "SO2932-2"] -> "SO2932-3". Gaps are never reused."""
	pattern = re.compile(rf"^{re.escape(sales_order)}-(\d+)$", re.IGNORECASE)
	used = [int(m.group(1)) for m in (pattern.match(b or "") for b in existing) if m]
	return f"{sales_order}-{max(used, default=0) + 1}"


def _sales_order(doc):
	return next((r.against_sales_order for r in doc.get("items", []) if r.get("against_sales_order")), None)


def set_bol_number(doc, method=None):
	"""Delivery Note.before_insert."""
	if doc.get("is_return"):
		return
	if doc.get("amended_from"):
		doc.nortek_bol_no = frappe.db.get_value("Delivery Note", doc.amended_from, "nortek_bol_no")
		return
	so = _sales_order(doc)
	if not so:
		return
	existing = frappe.get_all("Delivery Note", filters={"nortek_bol_no": ("like", f"{so}-%")}, pluck="nortek_bol_no")
	doc.nortek_bol_no = next_bol_number(so, existing)


# ---- Lot picking ------------------------------------------------------------------------------------------------

def plan_picks(qty, candidates):
	"""Split qty lb over candidate lots in order. candidates: [(lot, shelf, lbs available)].
	Returns [(lot, shelf, lbs)]; anything left over (not enough stock) is returned as (None, None, lbs)."""
	left, out = flt(qty, 3), []
	for lot, shelf, avail in candidates:
		if left <= TOLERANCE:
			break
		take = min(left, flt(avail, 3))
		if take <= TOLERANCE:
			continue
		out.append((lot, shelf, flt(take, 3)))
		left = flt(left - take, 3)
	if left > TOLERANCE:
		out.append((None, None, left))
	return out


def boxes_for(qty, box_size):
	"""Number of boxes for a line: whole boxes plus one for any partial."""
	box = flt(box_size)
	if box <= 0:
		return 0
	return math.ceil(flt(qty, 3) / box - TOLERANCE)


def _lot_stock(item_code):
	"""[(lot, shelf, lbs)] for one product, oldest lot first."""
	return [(r.batch_no, r.warehouse, flt(r.qty, 3)) for r in frappe.db.sql("""
		select sbe.batch_no, sle.warehouse, sum(sbe.qty) as qty
		from `tabStock Ledger Entry` sle
		join `tabSerial and Batch Entry` sbe on sbe.parent = sle.serial_and_batch_bundle
		join `tabBatch` b on b.name = sbe.batch_no
		where sle.is_cancelled = 0 and sle.item_code = %s and b.disabled = 0
		group by sbe.batch_no, sle.warehouse
		having sum(sbe.qty) > 0.001
		order by coalesce(b.manufacturing_date, date(b.creation)), b.creation, sbe.batch_no, sle.warehouse""",
		item_code, as_dict=True)]


def _ticket_lot(so_detail):
	"""The lot made for this order line by its batch ticket, if any."""
	if not so_detail:
		return None
	ticket = frappe.db.get_value("Sales Order Item", so_detail, "nortek_batch_ticket")
	return frappe.db.get_value("Batch Ticket", ticket, "lot_no") if ticket else None


def order_candidates(stock, preferred=None, used=None):
	"""Put the preferred lot first and take off lbs already picked on this shipment."""
	used = used or {}
	rows = [(lot, shelf, flt(q - used.get((lot, shelf), 0), 3)) for lot, shelf, q in stock]
	if preferred:
		p = preferred.upper()
		rows = [r for r in rows if r[0].upper() == p] + [r for r in rows if r[0].upper() != p]
	return [r for r in rows if r[2] > TOLERANCE]


def _has_batch(item_code):
	return cint(frappe.get_cached_value("Item", item_code, "has_batch_no"))


def pick_lots(doc, method=None):
	"""Delivery Note.before_validate, drafts only: suggest lots for lines that don't have one yet and keep the
	shelf in step with a lot typed in by hand."""
	if doc.docstatus != 0 or doc.get("is_return"):
		return
	stock_cache, used = {}, {}

	def stock(item):
		if item not in stock_cache:
			stock_cache[item] = _lot_stock(item)
		return stock_cache[item]

	# Lots already chosen count against what's left for the other lines.
	for r in doc.items:
		if r.item_code and r.get("batch_no") and r.warehouse:
			used[(r.batch_no, r.warehouse)] = used.get((r.batch_no, r.warehouse), 0) + flt(r.stock_qty or r.qty)

	new_items = []
	for r in doc.items:
		new_items.append(r)
		if not r.item_code or not _has_batch(r.item_code):
			continue
		if r.get("batch_no"):
			_fix_shelf(r, stock(r.item_code))
			_set_boxes(r)
			continue
		qty = flt(r.stock_qty or r.qty)
		if qty <= TOLERANCE:
			continue
		picks = plan_picks(qty, order_candidates(stock(r.item_code), _ticket_lot(r.get("so_detail")), used))
		factor = flt(r.conversion_factor) or 1
		for i, (lot, shelf, lbs) in enumerate(picks):
			if lot is None:
				if i == 0:
					break  # nothing on hand: leave the line as it is
				row = _copy_row(doc, r)
				row.qty = flt(lbs / factor, 3)
				row.batch_no = None
				new_items.append(row)
				continue
			row = r if i == 0 else _copy_row(doc, r)
			row.qty = flt(lbs / factor, 3)
			row.stock_qty = lbs
			row.batch_no = lot
			row.warehouse = shelf
			if hasattr(row, "use_serial_batch_fields"):
				row.use_serial_batch_fields = 1
			used[(lot, shelf)] = used.get((lot, shelf), 0) + lbs
			_set_boxes(row)
			if i > 0:
				new_items.append(row)
	if len(new_items) != len(doc.items):
		doc.set("items", [])
		for idx, row in enumerate(new_items, 1):
			row.idx = idx
			doc.append("items", row)


def _copy_row(doc, r):
	data = r.as_dict(no_default_fields=True)
	for f in ("serial_and_batch_bundle", "batch_no", "nortek_boxes", "nortek_box_size"):
		data.pop(f, None)
	return frappe.get_doc({**data, "doctype": r.doctype})


def _fix_shelf(row, stock):
	"""A lot typed in by hand: if it isn't on the line's shelf, use the shelf that holds it."""
	shelves = [shelf for lot, shelf, q in stock if lot.upper() == row.batch_no.upper()]
	if shelves and row.warehouse not in shelves:
		row.warehouse = shelves[0]


def _set_boxes(row):
	if not row.get("batch_no"):
		return
	if not flt(row.get("nortek_box_size")):
		row.nortek_box_size = flt(frappe.db.get_value("Batch", row.batch_no, "nortek_box_size"))
	if not cint(row.get("nortek_boxes")):
		row.nortek_boxes = boxes_for(row.stock_qty or row.qty, row.nortek_box_size)


def default_ship_date(doc, method=None):
	"""Delivery Note.validate."""
	if not doc.get("nortek_ship_date"):
		doc.nortek_ship_date = doc.posting_date
	if not doc.get("nortek_ship_via"):
		so = _sales_order(doc)
		if so:
			doc.nortek_ship_via = frappe.db.get_value("Sales Order", so, "nortek_ship_via")


# ---- BOL print data and saved versions ---------------------------------------------------------------------------

def nortek_bol_context(doc):
	"""Extra values the BOL and packing slip print (a Jinja method): order date, terms and sales rep from the order."""
	so = _sales_order(doc)
	order = frappe.db.get_value("Sales Order", so, ["transaction_date", "payment_terms_template"], as_dict=True) \
		if so else None
	rep = doc.sales_team[0].sales_person if doc.get("sales_team") else None
	if not rep and so:
		rep = frappe.db.get_value("Sales Team", {"parenttype": "Sales Order", "parent": so}, "sales_person")
	return frappe._dict({
		"sales_order": so,
		"order_date": order.transaction_date if order else None,
		"terms": (order.payment_terms_template if order else None) or "",
		"sales_rep": rep or "",
		"net_weight": flt(sum(flt(r.stock_qty or r.qty) for r in doc.items), 1),
		"boxes": sum(cint(r.get("nortek_boxes")) for r in doc.items),
	})


@frappe.whitelist()
def save_bol(delivery_note):
	"""Keep a PDF of the BOL as it prints now: SO2932-1-v1.pdf, then -v2 after an edit, and so on."""
	doc = frappe.get_doc("Delivery Note", delivery_note)
	doc.check_permission("read")
	return _save_bol(doc)


def _save_bol(doc):
	bol = doc.nortek_bol_no or doc.name
	existing = frappe.get_all("File", filters={"attached_to_doctype": "Delivery Note",
		"attached_to_name": ("in", _family(doc)), "file_name": ("like", f"{bol}-v%.pdf")}, pluck="file_name")
	n = max([int(m.group(1)) for m in (re.search(r"-v(\d+)\.pdf$", f) for f in existing) if m], default=0) + 1
	pdf = frappe.get_print("Delivery Note", doc.name, BOL_FORMAT, as_pdf=True, no_letterhead=1)
	f = frappe.get_doc({"doctype": "File", "file_name": f"{bol}-v{n}.pdf", "content": pdf, "is_private": 1,
		"attached_to_doctype": "Delivery Note", "attached_to_name": doc.name}).insert(ignore_permissions=True)
	return {"file_name": f.file_name, "file_url": f.file_url, "version": n}


def _family(doc):
	"""This shipment and the ones it was redone from, so versions keep counting across a redo."""
	names, cur = [doc.name], doc.get("amended_from")
	while cur and cur not in names:
		names.append(cur)
		cur = frappe.db.get_value("Delivery Note", cur, "amended_from")
	return names


def save_bol_on_submit(doc, method=None):
	"""Delivery Note.on_submit: keep the BOL as shipped (in the background, after the shipment is saved)."""
	if doc.get("nortek_bol_no"):
		frappe.enqueue("nortek_erp.nortek_shipping.shipment.save_bol_job", delivery_note=doc.name,
			enqueue_after_commit=True)


def save_bol_job(delivery_note):
	try:
		_save_bol(frappe.get_doc("Delivery Note", delivery_note))
	except Exception:
		frappe.log_error(title="Nortek BOL PDF", message=frappe.get_traceback())

