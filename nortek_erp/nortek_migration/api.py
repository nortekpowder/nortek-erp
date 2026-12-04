"""Idempotent bulk upsert used by the migration loaders.

Records are matched on a key field (a Digit ID, a source key, or the record
name), so re-running a load updates in place instead of duplicating.
System Manager only.
"""

import json

import frappe

ALLOWED = {"Customer", "Contact", "Address", "Item", "Warehouse", "Sales Person", "Payment Terms Template",
	"Supplier", "UOM", "Item Group"}


@frappe.whitelist(methods=["POST"])
def upsert_batch(doctype, records, key_field="name"):
	frappe.only_for("System Manager")
	if doctype not in ALLOWED:
		frappe.throw(f"Upsert not allowed for {doctype}")
	if isinstance(records, str):
		records = json.loads(records)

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
				before = doc.as_json()
				_apply(doc, rec)
				if doc.as_json() != before:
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
