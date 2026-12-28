"""Idempotent bulk upsert used by the migration loaders.

Records are matched on a key field (a Digit ID, a source key, or the record
name), so re-running a load updates in place instead of duplicating.
System Manager only.
"""

import json

import frappe

ALLOWED = {"Customer", "Contact", "Address", "Item", "Warehouse", "Sales Person", "Payment Terms Template",
	"Supplier", "UOM", "Item Group", "Customer Group"}


PROD_SITE = "nortekpowder.v.frappe.cloud"
# Frappe Cloud's own name for the prod site; frappe.local.site is this, not the domain.
PROD_SITES = {PROD_SITE, "erpnext-ekc-hlx.v.frappe.cloud"}
STOCK_STATUS_KEY = "nortek_inventory_refresh"


def _refuse_prod(go_ahead, confirm):
	if frappe.local.site in PROD_SITES and not (go_ahead == confirm and go_ahead in PROD_SITES):
		frappe.throw("Refusing to load into prod without Tom's go-ahead (site name typed twice).")
STATUS_KEY = "nortek_workbook_import"
# Load order matters: terms and reps before customers, customers before addresses and contacts.
WORKBOOK_ORDER = [("Payment Terms Template", "template_name"), ("Sales Person", "sales_person_name"),
	("Customer Group", "customer_group_name"), ("Customer", "customer_name"), ("Address", "nortek_source_key"), ("Contact", "nortek_source_key"),
	("Item", "item_code")]


@frappe.whitelist(methods=["POST"])
def upsert_batch(doctype, records, key_field="name"):
	frappe.only_for("System Manager")
	if isinstance(records, str):
		records = json.loads(records)
	return upsert(doctype, records, key_field)


@frappe.whitelist(methods=["POST"])
def import_workbook(file_name, prod_go_ahead=None, prod_go_ahead_confirm=None):
	"""Load master data from an uploaded copy of the Sales Order workbook (a File record).

	Runs in the background; poll import_status. On prod it refuses unless the site name is typed twice,
	which is only done with Tom's explicit go-ahead.
	"""
	frappe.only_for("System Manager")
	_refuse_prod(prod_go_ahead, prod_go_ahead_confirm)
	frappe.get_doc("File", file_name)  # must exist
	frappe.cache.set_value(STATUS_KEY, {"state": "queued", "file": file_name})
	frappe.enqueue(run_workbook_import, queue="long", timeout=3600, file_name=file_name, user=frappe.session.user)
	return {"state": "queued"}


@frappe.whitelist()
def import_status():
	frappe.only_for("System Manager")
	return frappe.cache.get_value(STATUS_KEY)


def run_workbook_import(file_name, user=None):
	from nortek_erp.nortek_migration.workbook import build

	status = {"state": "running", "file": file_name, "results": []}
	frappe.cache.set_value(STATUS_KEY, status)
	try:
		path = frappe.get_doc("File", file_name).get_full_path()
		out, report = build(path)
		status["report"] = {k: (v if k == "counts" else len(v)) for k, v in report.items()}
		_respect_payment_terms(out)
		for doctype, key in WORKBOOK_ORDER:
			# Drop empty values so a re-run never blanks a field someone filled in by hand.
			records = [{k: v for k, v in r.items() if v not in (None, "", [])} for r in out[doctype]]
			res = upsert(doctype, records, key)
			res["errors_sample"] = res["errors"][:20]
			res["errors"] = len(res["errors"])
			status["results"].append({"doctype": doctype, **res})
			frappe.cache.set_value(STATUS_KEY, status)
		for doctype, loader in (("Item Price", load_item_prices), ("Return Claim", load_return_claims)):
			res = loader(out.get(doctype, []))
			res["errors_sample"] = res["errors"][:20]
			res["errors"] = len(res["errors"])
			status["results"].append({"doctype": doctype, **res})
			frappe.cache.set_value(STATUS_KEY, status)
		status["cleanup"] = fold_location_customers(report)
		from nortek_erp.nortek_stock.opening import load_lots

		res = load_lots(out.get("Lot", []))
		res["errors_sample"] = res["errors"][:20]
		res["errors"] = len(res["errors"])
		status["results"].append({"doctype": "Lot", **res})
		status["state"] = "done"
	except Exception:
		status["state"] = "failed"
		status["error"] = frappe.get_traceback()[-2000:]
		frappe.log_error(title="Nortek workbook import")
	frappe.cache.set_value(STATUS_KEY, status)
	return status


def load_item_prices(records):
	"""One price per item and price list (the Stock Price tab's 50 lb per-lb price)."""
	res = {"created": 0, "updated": 0, "unchanged": 0, "errors": []}
	for rec in records:
		try:
			if not frappe.db.exists("Item", rec["item_code"]):
				res["errors"].append({"key": rec["item_code"], "error": "no such item"})
				continue
			name = frappe.db.get_value("Item Price", {"item_code": rec["item_code"], "price_list": rec["price_list"]})
			if name:
				if frappe.db.get_value("Item Price", name, "price_list_rate") == rec["price_list_rate"]:
					res["unchanged"] += 1
					continue
				doc = frappe.get_doc("Item Price", name)
				doc.price_list_rate = rec["price_list_rate"]
				doc.save(ignore_permissions=True)
				res["updated"] += 1
			else:
				frappe.get_doc({"doctype": "Item Price", **rec}).insert(ignore_permissions=True)
				res["created"] += 1
		except Exception as e:
			frappe.db.rollback()
			res["errors"].append({"key": rec.get("item_code"), "error": str(e)[:300]})
		frappe.db.commit()
	return res


def load_return_claims(records):
	"""Claims keep their workbook IDs (RMA-2026-001...); new claims continue the numbering."""
	res = {"created": 0, "updated": 0, "unchanged": 0, "errors": []}
	top = {}
	for rec in records:
		rec = {k: v for k, v in rec.items() if v not in (None, "", [])}
		name = rec.pop("name")
		try:
			if frappe.db.exists("Return Claim", name):
				doc = frappe.get_doc("Return Claim", name)
				before = _snapshot(doc)
				doc.update(rec)
				doc.flags.ignore_links = True  # history refers to orders that load in Phase 6
				if _snapshot(doc) != before:
					doc.save(ignore_permissions=True)
					res["updated"] += 1
				else:
					res["unchanged"] += 1
			else:
				doc = frappe.get_doc({"doctype": "Return Claim", **rec})
				doc.flags.ignore_links = True
				doc.insert(ignore_permissions=True, set_name=name)
				res["created"] += 1
			prefix, _, number = name.rpartition("-")
			if number.isdigit():
				top[prefix + "-"] = max(top.get(prefix + "-", 0), int(number))
		except Exception as e:
			frappe.db.rollback()
			res["errors"].append({"key": name, "error": str(e)[:300]})
		frappe.db.commit()
	from nortek_erp.setup.selling import _bump_series

	for prefix, number in top.items():
		_bump_series(prefix, number)
	frappe.db.commit()
	return res


def _respect_payment_terms(out):
	"""Payment terms are managed in the UI: templates are only seeded on a site that has none, and a
	customer whose workbook terms no longer exist on the site keeps the value as a note instead."""
	existing = set(frappe.get_all("Payment Terms Template", pluck="name"))
	if existing:
		out["Payment Terms Template"] = []
	else:
		existing = {t["template_name"] for t in out["Payment Terms Template"]}
	for c in out["Customer"]:
		term = c.get("payment_terms")
		if term and term not in existing:
			c["payment_terms"] = None
			note = f"Payment terms in workbook: {term}"
			c["customer_details"] = "\n".join(filter(None, [c.get("customer_details"), note]))


# Notes left by earlier loads, when these terms were dropped instead of mapped (Tom, Dec 7).
STALE_TERM_NOTES = ("Payment terms in workbook: ACH", "Payment terms in workbook: Payment in Advance")


def fold_location_customers(report):
	"""After the upsert has relinked location ship-tos and contacts to the parent, remove what earlier
	loads created for "Customer - Location" rows: their bill-to addresses and the customers themselves.
	A customer that already has transactions is kept and reported, never force-deleted. Idempotent."""
	res = {"customers_deleted": 0, "addresses_deleted": 0, "kept": [], "notes_cleaned": 0}
	res["contacts_deleted"] = 0
	for key in report.get("dropped_contact_keys", []):
		for contact in frappe.get_all("Contact", {"nortek_source_key": key}, pluck="name"):
			frappe.delete_doc("Contact", contact, ignore_permissions=True)
			res["contacts_deleted"] += 1
	frappe.db.commit()  # a failed delete below rolls back only its own customer
	for row in report.get("location_map", {}):
		for addr in frappe.get_all("Address", {"nortek_source_key": f"wb:{row}:bill"}, pluck="name"):
			frappe.delete_doc("Address", addr, ignore_permissions=True)
			res["addresses_deleted"] += 1
		frappe.db.commit()
		if not frappe.db.exists("Customer", row):
			continue
		try:
			frappe.delete_doc("Customer", row, ignore_permissions=True)
			res["customers_deleted"] += 1
		except (frappe.LinkExistsError, frappe.ValidationError) as e:
			frappe.db.rollback()
			res["kept"].append({"customer": row, "reason": str(e)[:200]})
		frappe.db.commit()
	for name, details in frappe.get_all("Customer", {"customer_details": ["like", "%Payment terms in workbook:%"]},
			["name", "customer_details"], as_list=True):
		lines = [l for l in (details or "").split("\n") if l.strip() not in STALE_TERM_NOTES]
		if len(lines) != len((details or "").split("\n")):
			frappe.db.set_value("Customer", name, "customer_details", "\n".join(lines) or None)
			res["notes_cleaned"] += 1
	frappe.db.commit()
	return res


def upsert(doctype, records, key_field="name"):
	if doctype not in ALLOWED:
		frappe.throw(f"Upsert not allowed for {doctype}")

	result = {"created": 0, "updated": 0, "unchanged": 0, "errors": []}
	for rec in records:
		key = rec.get(key_field)
		try:
			existing = None
			if key:
				existing = key if key_field == "name" and frappe.db.exists(doctype, key) else (
					frappe.db.get_value(doctype, {key_field: key}, "name") if key_field != "name" else None
				)
			if existing:
				doc = frappe.get_doc(doctype, existing)
				before = _snapshot(doc)
				_apply(doc, rec)
				if _snapshot(doc) != before:
					doc.save(ignore_permissions=True)
					result["updated"] += 1
				else:
					result["unchanged"] += 1
			else:
				doc = frappe.get_doc({"doctype": doctype, **{k: v for k, v in rec.items() if k != "name" or key_field == "name"}})
				if key_field == "name" and key:
					doc.name = key
				doc.insert(ignore_permissions=True, set_name=key if key_field == "name" else None)
				result["created"] += 1
		except Exception as e:
			frappe.db.rollback()
			result["errors"].append({"key": key, "error": str(e)[:300]})
			continue
		frappe.db.commit()
	return result


def _apply(doc, rec):
	for field, value in rec.items():
		if field in ("name", "doctype"):
			continue
		if isinstance(value, list):
			# Child tables (e.g. Address/Contact links, sales_team) are replaced wholesale.
			doc.set(field, [])
			for row in value:
				doc.append(field, row)
		else:
			doc.set(field, value)


_META = {"name", "owner", "creation", "modified", "modified_by", "idx", "parent", "parenttype", "parentfield",
	"docstatus", "doctype"}


def _snapshot(doc):
	"""Field values only, so replacing identical child rows doesn't count as a change."""
	out = {}
	for k, v in doc.as_dict(no_default_fields=False).items():
		if k in _META or k.startswith("_"):
			continue
		if isinstance(v, list):
			v = [{ck: cv for ck, cv in (r.items() if isinstance(r, dict) else r.as_dict().items())
				if ck not in _META and not ck.startswith("_")} for r in v]
		out[k] = v
	return frappe.as_json(out)


@frappe.whitelist(methods=["POST"])
def refresh_inventory(file_name=None, rows=None, prod_go_ahead=None, prod_go_ahead_confirm=None):
	"""Set every lot to match the STOCK tab of an inventory file (Tom, Dec 17): an uploaded File, or its rows as a
	JSON list (CODE at index 2, Lot No 4, Qty Stock 5, Box Size 6, Full Box 7, Partial 8, Location 9, CUSTOMER 10,
	NOTES 11). Background job; poll refresh_status. Lots made by batch tickets are left alone."""
	frappe.only_for("System Manager")
	_refuse_prod(prod_go_ahead, prod_go_ahead_confirm)
	if isinstance(rows, str):
		rows = json.loads(rows)
	if not rows:
		frappe.get_doc("File", file_name)
	frappe.cache.set_value(STOCK_STATUS_KEY, {"state": "queued", "file": file_name})
	frappe.enqueue(run_inventory_refresh, queue="long", timeout=3600, file_name=file_name, rows=rows)
	return {"state": "queued"}


@frappe.whitelist()
def refresh_status():
	frappe.only_for("System Manager")
	return frappe.cache.get_value(STOCK_STATUS_KEY)


def run_inventory_refresh(file_name=None, rows=None):
	import collections

	from nortek_erp.nortek_migration.workbook import STOCK_COLS, build_stock, lot_records
	from nortek_erp.nortek_stock.opening import sync_lots
	from nortek_erp.nortek_stock.stock_hooks import flag_empty_lots

	status = {"state": "running", "file": file_name}
	frappe.cache.set_value(STOCK_STATUS_KEY, status)
	try:
		if rows:
			report = collections.defaultdict(list)
			records = lot_records(rows, STOCK_COLS, report)
		else:
			records, report = build_stock(frappe.get_doc("File", file_name).get_full_path())
		status["lots_in_file"] = len(records)
		status["lbs_in_file"] = round(sum(p["qty"] for r in records for p in r["places"]), 3)
		status["report"] = {k: v for k, v in report.items()}
		res = sync_lots(records)
		flag_empty_lots()
		res["errors_sample"] = res["errors"][:20]
		res["errors"] = len(res["errors"])
		status.update(res, state="done")
	except Exception:
		status["state"] = "failed"
		status["error"] = frappe.get_traceback()[-2000:]
		frappe.log_error(title="Nortek inventory refresh")
	frappe.cache.set_value(STOCK_STATUS_KEY, status)
	return status


HISTORY_STATUS_KEY = "nortek_history_import"


@frappe.whitelist(methods=["POST"])
def import_order_history(file_name, matches=None, prod_go_ahead=None, prod_go_ahead_confirm=None):
	"""Load the workbook's sales orders and shipments (Phase 6) from an uploaded File, in the background.
	matches: optional {workbook customer name: ERP customer} Tom confirmed. Poll history_status."""
	frappe.only_for("System Manager")
	_refuse_prod(prod_go_ahead, prod_go_ahead_confirm)
	frappe.get_doc("File", file_name)
	if isinstance(matches, str):
		matches = json.loads(matches) if matches else None
	frappe.cache.set_value(HISTORY_STATUS_KEY, {"state": "queued", "file": file_name})
	frappe.enqueue(run_order_history, queue="long", timeout=4 * 3600, file_name=file_name, matches=matches)
	return {"state": "queued"}


@frappe.whitelist()
def history_status():
	frappe.only_for("System Manager")
	return frappe.cache.get_value(HISTORY_STATUS_KEY)


def run_order_history(file_name, matches=None):
	from nortek_erp.nortek_migration import history_load

	status = {"state": "running", "file": file_name}

	def save():
		frappe.cache.set_value(HISTORY_STATUS_KEY, status)

	save()
	try:
		path = frappe.get_doc("File", file_name).get_full_path()
		history_load.run(path, status, save, matches)
		orders = status.get("orders", {})
		orders["errors_sample"] = orders.get("errors", [])[:20]
		orders["errors"] = len(orders.get("errors", []))
		status["state"] = "done"
	except Exception:
		status["state"] = "failed"
		status["error"] = frappe.get_traceback()[-2000:]
		frappe.log_error(title="Nortek order history import")
	save()
	return status
