"""Load the workbook's sales orders and shipments into the ERP (Phase 6, Tom Dec 28).

- Every order keeps its workbook number (SO2 ... SO3128). History orders are submitted and Closed; open orders
  stay open with the lbs already shipped counted on each line. No Delivery Notes: stock and the ledger are untouched.
- Shipments tab rows become Shipment Log records (lot, tracking #, BOL #, freight), linked to the order line.
- Re-running with a newer file adds new orders, updates shipped lbs and closes orders that finished. An order
  number that already exists as a real ERP order (not loaded from the workbook) is never touched.
- The sales order counter moves up to the highest number loaded, so the next new order continues from there.
"""

import frappe
from frappe.utils import flt

from nortek_erp.nortek_migration import history

COMMIT_EVERY = 25


def run(path, status, save_status, matches=None):
	from nortek_erp.nortek_migration.api import upsert
	from nortek_erp.nortek_migration.workbook import build
	from nortek_erp.setup.selling import SO_PREFIX, _bump_series

	out, wb_report = build(path)
	status["customers_added"] = add_new_customers(path, out, wb_report, matches)
	customers = frappe.get_all("Customer", pluck="name")
	orders, shipments, report = history.load(path, customers, wb_report["customer_aliases"],
		wb_report["location_map"], matches)
	status["report"] = {k: (v if k == "unmatched_names" else len(v)) for k, v in report.items()}
	status["unmatched_names"] = report.get("unmatched_names", [])
	save_status()

	# Product codes on orders that aren't in the catalog yet come from the workbook's Products tab.
	codes = {ln["item_code"].upper() for o in orders for ln in o["lines"]}
	have = {c.upper() for c in frappe.get_all("Item", pluck="name")}
	missing = codes - have
	if missing:
		res = upsert("Item", [r for r in out["Item"] if r["item_code"].upper() in missing], "item_code")
		status["items_added"] = res.get("created", 0)
	canon = {c.upper(): c for c in frappe.get_all("Item", pluck="name")}

	company = frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name", limit=1)[0]
	res = {"created": 0, "updated": 0, "unchanged": 0, "skipped_real_order": [], "errors": []}
	status["orders"] = res
	addresses = {}
	for i, o in enumerate(orders, 1):
		frappe.db.savepoint("nortek_so")
		try:
			for ln in o["lines"]:
				ln["item_code"] = canon.get(ln["item_code"].upper(), ln["item_code"])
			if frappe.db.exists("Sales Order", o["name"]):
				outcome = _refresh(o)
				if outcome == "real":
					res["skipped_real_order"].append(o["name"])
				else:
					res[outcome] += 1
			else:
				_create(o, company, addresses)
				res["created"] += 1
		except Exception as e:
			frappe.db.rollback(save_point="nortek_so")
			frappe.message_log = []
			res["errors"].append({"so": o["name"], "error": str(e)[:300]})
		if i % COMMIT_EVERY == 0:
			frappe.db.commit()
			status["progress"] = f"{i} of {len(orders)} orders"
			save_status()
	frappe.db.commit()

	top = max((int(o["name"][2:]) for o in orders), default=0)
	_bump_series(SO_PREFIX, top)
	status["next_so"] = f"{SO_PREFIX}{top + 1}"

	status["shipments"] = load_shipments(shipments)
	frappe.db.commit()
	return status


def add_new_customers(path, out, wb_report, matches=None):
	"""Customers that are on the workbook's Customers tab but not in the ERP yet, and that orders use, are added
	from that tab (same rules as the Phase 1 load). Ship-to locations ("Ship-to location of ...") are not:
	those wait for Tom to say which customer they belong to."""
	from nortek_erp.nortek_migration.api import upsert

	customers = frappe.get_all("Customer", pluck="name")
	_, _, report = history.load(path, customers, wb_report["customer_aliases"], wb_report["location_map"], matches)
	wanted = {u["customer"] for u in report.get("unmatched_names", [])}
	recs = [c for c in out["Customer"] if c["customer_name"] in wanted
		and "ship-to location" not in (c.get("customer_details") or "").lower()]
	if not recs:
		return []
	res = upsert("Customer", recs, "customer_name")
	return [c["customer_name"] for c in recs if frappe.db.exists("Customer", c["customer_name"])] + (
		[{"errors": res["errors"]}] if res["errors"] else [])


def _address(key, cache):
	if not key:
		return None
	if key not in cache:
		cache[key] = frappe.db.get_value("Address", {"nortek_source_key": key})
	return cache[key]


def _create(o, company, addresses):
	so = frappe.new_doc("Sales Order")
	so.update({
		"customer": o["customer"], "transaction_date": o["transaction_date"], "company": company,
		"delivery_date": max(ln["delivery_date"] for ln in o["lines"]), "po_no": o["po_no"] or None,
		"order_type": "Sales", "ignore_pricing_rule": 1, "nortek_history": 1,
	})
	address = _address(o["address_key"], addresses)
	if address:
		so.shipping_address_name = address
	for ln in o["lines"]:
		so.append("items", {"item_code": ln["item_code"], "qty": ln["qty"], "rate": ln["rate"],
			"delivery_date": ln["delivery_date"], "description": ln["description"] or None,
			"nortek_line_note": ln["note"] or None})
	so.flags.ignore_permissions = True
	so.flags.nortek_history = True
	# The workbook reuses PO text like "EMAIL" or "PANELS" across orders; ERPNext would refuse the second one.
	so.validate_po = lambda: None
	so.insert(set_name=o["name"])
	so.submit()
	_set_shipped(so, o)


def _refresh(o):
	so = frappe.get_doc("Sales Order", o["name"])
	if so.docstatus == 2 and not so.get("nortek_history"):
		# A cancelled ERP order using a workbook number (dev test orders): move it aside and load the real one.
		frappe.rename_doc("Sales Order", so.name, f"{so.name}-CANCELLED", force=True, show_alert=False)
		_create(o, frappe.db.get_value("Sales Order", f"{so.name}-CANCELLED", "company"), {})
		return "created"
	if not so.get("nortek_history") or so.docstatus != 1:
		return "real"
	before = (so.status, [flt(r.delivered_qty) for r in so.items])
	_set_shipped(so, o)
	so.reload()
	return "unchanged" if before == (so.status, [flt(r.delivered_qty) for r in so.items]) else "updated"


def _set_shipped(so, o):
	"""Count the lbs already shipped on each line (no Delivery Note), then close finished orders."""
	rows = sorted(so.items, key=lambda r: r.idx)
	lines = o["lines"]
	for row, ln in zip(rows, lines):
		if row.item_code.upper() == ln["item_code"].upper() and flt(row.delivered_qty) != flt(ln["delivered_qty"]):
			frappe.db.set_value("Sales Order Item", row.name, "delivered_qty", ln["delivered_qty"], update_modified=False)
	total = sum(flt(ln["qty"]) for ln in lines) or 1
	done = sum(min(flt(ln["delivered_qty"]), flt(ln["qty"])) for ln in lines)
	frappe.db.set_value("Sales Order", so.name, "per_delivered", flt(done / total * 100, 2), update_modified=False)
	so.reload()
	if not o["is_open"]:
		if so.status != "Closed":
			so.update_status("Closed")
	else:
		if so.status == "Closed":
			so.update_status("Draft")  # ERPNext's "re-open"
		so.set_status(update=True)
		so.update_reserved_qty()


def load_shipments(records):
	"""Upsert Shipment Log rows by their source key and link each to its order line (same SO and product)."""
	res = {"created": 0, "updated": 0, "unchanged": 0, "errors": []}
	existing = {r.source_key: r for r in frappe.get_all("Shipment Log", fields=["name", "source_key", "so_detail"])}
	lines = {}
	for so, code, name in frappe.db.sql("""select soi.parent, soi.item_code, soi.name from `tabSales Order Item` soi
			join `tabSales Order` so on so.name = soi.parent where so.docstatus = 1 order by soi.idx"""):
		lines.setdefault((so, code.upper()), name)
	so_customer = dict(frappe.get_all("Sales Order", filters={"docstatus": 1}, fields=["name", "customer"], as_list=True))
	so_names = set(so_customer)
	items = {c.upper(): c for c in frappe.get_all("Item", pluck="name")}
	for i, rec in enumerate(records, 1):
		frappe.db.savepoint("nortek_ship")
		try:
			rec = dict(rec)
			rec["item_code"] = items.get(rec["item_code"].upper())
			if rec["sales_order"] not in so_names:
				rec["sales_order"] = None
			if not rec.get("customer") and rec["sales_order"]:
				# The Shipments tab often uses short names ("UPC", "WAVE GA"); the order says who it was.
				rec["customer"] = so_customer.get(rec["sales_order"])
			rec["so_detail"] = lines.get((rec["sales_order"], (rec["item_code"] or "").upper())) if rec["sales_order"] else None
			old = existing.get(rec["source_key"])
			if old:
				doc = frappe.get_doc("Shipment Log", old.name)
				changed = {k: v for k, v in rec.items() if str(doc.get(k) or "") != str(v or "")}
				if changed:
					doc.update(changed)
					doc.save(ignore_permissions=True)
					res["updated"] += 1
				else:
					res["unchanged"] += 1
			else:
				frappe.get_doc({"doctype": "Shipment Log", **rec}).insert(ignore_permissions=True)
				res["created"] += 1
		except Exception as e:
			frappe.db.rollback(save_point="nortek_ship")
			res["errors"].append({"row": rec.get("source_key"), "error": str(e)[:200]})
		if i % 200 == 0:
			frappe.db.commit()
	res["errors_sample"] = res["errors"][:20]
	res["errors"] = len(res["errors"])
	return res
