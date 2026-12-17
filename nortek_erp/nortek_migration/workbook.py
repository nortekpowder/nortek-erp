"""Turn the read-only Sales Order workbook into upsert payloads for ERPNext master data.

Pure Python (no Frappe import): used on the site by api.import_workbook and from the command line by
tools/migration/workbook/transform.py <workbook.xlsx> <out_dir>.

Writes one JSON file per doctype (records ready for nortek_migration.api.upsert_batch)
plus report.json listing everything that was skipped or needs Tom's eyes.
Opens the workbook read-only and never writes to it. No network access.
"""

import collections
import json
import re
import sys
from pathlib import Path

import openpyxl

from nortek_erp.nortek_stock.lots import lot_date

from nortek_erp.nortek_product.code_parser import parse

COUNTRIES = {"US": "United States", "CA": "Canada", "AE": "United Arab Emirates", "GB": "United Kingdom",
	"PH": "Philippines", "CN": "China"}

# Workbook spellings -> template. Tom (Dec 7): ACH customers move to Net 30 and Payment in Advance
# customers to Due on Receipt; neither is a template of its own. Templates are managed in the UI after
# the first load; the import only links to templates that exist on the site.
TERMS = {"net 30": ("Net 30", 30), "net 45": ("Net 45", 45), "net 15": ("Net 15", 15),
	"payment on receipt": ("Due on Receipt", 0), "due on receipt": ("Due on Receipt", 0),
	"ach": ("Net 30", 30), "payment in advance": ("Due on Receipt", 0)}
STOCK_UOM = "lbs"  # must match nortek_erp.setup.defaults.STOCK_UOM (checked by a test)

# Companies with divisions (Tom, Dec 7). The Customers tab has only "Parent - Division" rows. Each division
# stays its own customer, in a customer group named for the family, and a parent customer is added from the
# first division's bill-to, terms, rep and ship via. A contact listed on several divisions is one contact
# linked to all of them and the parent. Aliases are other spellings of the parent in order history.
CUSTOMER_FAMILIES = {
	"Mid-West Innovators, Inc.": {"group": "Mid-West Innovators", "aliases": ["Mid-West Innovators"]},
}

SALES_PARENT = "Sales Team"
# Returns tab names that differ from the customer record (Tom confirmed, Dec 8). Matched case-insensitively.
RETURN_CUSTOMER_ALIASES = {
	"momentum manufacturing": "Momentum Manufacturing Group",
	"peerless": "Peerless Coating LLC",
	"mannion fabrication": "Mannion Fabrication LLC",
	"performance powder coatings": "Performance Powder Coating, LLC - FL",
}
PRICE_LIST = "Standard Selling"  # must match nortek_erp.setup.selling.PRICE_LIST
CUSTOMER_GROUP = "Commercial"  # leaf group from the setup wizard; group nodes can't be assigned
TERRITORY = "All Territories"
EMAIL_RE = re.compile(r"[\w.+'-]+@[\w-]+(\.[\w-]+)+")


def s(v):
	if v is None:
		return ""
	if isinstance(v, float) and v.is_integer():
		v = int(v)
	return str(v).strip()


def rows(wb, sheet, header_row=2):
	for i, r in enumerate(wb[sheet].iter_rows(values_only=True)):
		if i > header_row and r and r[0] is not None and s(r[0]):
			yield r


def inventory_rows(wb):
	"""Inventory tab rows with a product code. The Type column (first) is often blank and no longer used."""
	for i, r in enumerate(wb["Inventory"].iter_rows(values_only=True)):
		if i > 2 and r and len(r) > 2 and s(r[2]):
			yield r


# Column positions of the lot sheets. The workbook's Inventory tab holds a Total column; the newer STOCK tab of
# "1-Inventory-2026.xlsx" (Tom, Dec 17) has Qty Stock = Box Size x Full Box + Partial.
INVENTORY_COLS = {"code": 2, "lot": 4, "box": 5, "full": 6, "partial": 7, "qty": 8, "location": 9, "customer": 10,
	"notes": 11}
STOCK_COLS = {"code": 2, "lot": 4, "qty": 5, "box": 6, "full": 7, "partial": 8, "location": 9, "customer": 10,
	"notes": 11}


def stock_rows(wb):
	"""STOCK tab rows (after the header) that have a product code."""
	for i, r in enumerate(wb["STOCK"].iter_rows(values_only=True)):
		if i > 0 and r and len(r) > 2 and s(r[2]):
			yield r


def lot_records(sheet_rows, cols, report):
	"""One record per lot. A lot split over two places has a row per place. A lot number that two products
	share gets the product code added for the second product (ERP lot numbers are unique)."""

	def num(v):
		return v if isinstance(v, (int, float)) else 0

	inv = [tuple(r) + (None,) * 12 for r in sheet_rows if len(r) > cols["lot"] and s(r[cols["lot"]])]
	codes_by_lot = collections.defaultdict(set)
	for r in inv:
		codes_by_lot[s(r[cols["lot"]]).upper()].add(s(r[cols["code"]]))
	lots = {}
	for r in inv:
		code, lot = s(r[cols["code"]]), s(r[cols["lot"]]).upper()
		made = lot_date(lot)
		total = num(r[cols["qty"]])
		if total <= 0:
			report["lots_empty_skipped"].append(lot)
			continue
		if len(codes_by_lot[lot]) > 1 and code != sorted(codes_by_lot[lot])[0]:
			report["lots_renamed"].append({"lot": lot, "code": code, "loaded_as": f"{lot}-{code}"})
			lot = f"{lot}-{code}"
		rec = lots.setdefault(lot, {"batch_id": lot, "item": code, "manufacturing_date": None, "box_size": None,
			"full_boxes": 0, "partial_lb": 0, "notes": [], "places": []})
		rec["manufacturing_date"] = made.isoformat() if made else None
		if num(r[cols["box"]]) and not rec["box_size"]:
			rec["box_size"] = r[cols["box"]]
		rec["full_boxes"] += int(num(r[cols["full"]]))
		rec["partial_lb"] += num(r[cols["partial"]])
		rec["places"].append({"location": s(r[cols["location"]]), "qty": round(float(total), 3)})
		# Tom (Dec 10): Reserved For / Customer is kept as a note on the lot, not a hold.
		if s(r[cols["customer"]]):
			rec["notes"].append(f"Reserved For: {s(r[cols['customer']])}")
		if s(r[cols["notes"]]):
			rec["notes"].append(s(r[cols["notes"]]))
	return list(lots.values())


def build_stock(path):
	"""Lots from the STOCK tab of the inventory file."""
	wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
	report = collections.defaultdict(list)
	return lot_records(stock_rows(wb), STOCK_COLS, report), report


def norm_zip(z, country):
	z = s(z)
	if country == "US" and z.isdigit() and 3 <= len(z) < 5:
		return z.zfill(5)
	return z


PHONE_OK = re.compile(r"^\+?[\d\s().-]{7,}$")


def clean_phone(raw):
	"""Return (phone ERPNext will accept or "", leftover text). '516-442-3340 x 102' -> ('516-442-3340', 'x 102')."""
	raw = s(raw)
	# Frappe's phone check allows digits and + - ( ) . space, at most 20 characters.
	if not raw or (PHONE_OK.match(raw) and len(raw) <= 20):
		return raw, ""
	m = re.match(r"^\+?[\d\s().-]{7,}", raw)
	if m and len(m.group(0).strip(" .-")) <= 20:
		return m.group(0).strip(" .-"), raw[m.end():].strip()
	return "", raw


def clean_website(raw):
	"""Drop tracking query strings; ERPNext's website field holds 140 characters."""
	url = s(raw).split("?")[0]
	return url if len(url) <= 140 else ""


def split_name(full):
	parts = full.split()
	if len(parts) <= 1:
		return full, ""
	return " ".join(parts[:-1]), parts[-1]


def parse_other_contacts(text):
	"""'Name <email>; Name2 <email2>' -> [(name, email)]. Anything else is returned as leftover text."""
	people, leftover = [], []
	for chunk in re.split(r";|\n", text):
		chunk = chunk.strip()
		if not chunk:
			continue
		m = re.fullmatch(r"(.*?)\s*<\s*([^>]+)\s*>", chunk)
		if m and EMAIL_RE.fullmatch(m.group(2).strip()):
			people.append((m.group(1).strip() or m.group(2).strip(), m.group(2).strip()))
		elif EMAIL_RE.fullmatch(chunk):
			people.append((chunk, chunk))
		else:
			leftover.append(chunk)
	return people, leftover


def build(path):
	"""path: file path or file-like object of the .xlsx."""
	wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
	report = collections.defaultdict(list)
	report["location_map"] = {}  # location row -> parent and the Address source key, for loading history
	out = {k: [] for k in ("Payment Terms Template", "Sales Person", "Customer Group", "Customer", "Address",
		"Contact", "Item", "Item Price", "Return Claim")}
	report["customer_aliases"] = {a: p for p, f in CUSTOMER_FAMILIES.items() for a in f["aliases"]}
	report["dropped_contact_keys"] = []  # duplicates of a family contact left by earlier loads

	# ---- customers -------------------------------------------------------------
	cust_rows = list(rows(wb, "Customers"))
	names = {s(r[0]) for r in cust_rows}

	def parent_of(name):
		# "Customer - Location" rows fold into the parent customer as an extra ship-to address (Tom, Dec 7).
		# The location's bill-to, terms and rep are dropped; its contacts and notes move to the parent.
		if " - " in name:
			prefix = name.split(" - ")[0].strip()
			if prefix in names - {name}:
				return prefix
		return None

	def family_of(name):
		prefix = name.split(" - ")[0].strip() if " - " in name else None
		return prefix if prefix in CUSTOMER_FAMILIES else None

	family_contacts = {}  # (parent, name, email) -> contact record
	family_rows = collections.defaultdict(list)  # parent -> division rows

	terms_seen, reps_seen = {}, set()
	customers, notes_extra = {}, collections.defaultdict(list)
	address_count = collections.Counter()

	for r in cust_rows:
		name = s(r[0])
		parent = parent_of(name)
		owner = parent or name
		family = family_of(name)
		if family:
			family_rows[family].append(r)
		if not parent:
			term = s(r[17])
			term_name = None
			if term:
				t = TERMS.get(term.lower())
				if t:
					term_name = t[0]
					terms_seen[t[0]] = t[1]
				else:
					notes_extra[name].append(f"Payment terms in workbook: {term}")
					report["payment_terms_to_notes"].append({"customer": name, "value": term})
			rep = s(r[19])
			if rep:
				reps_seen.add(rep)
			customers[name] = {
				"customer_name": name, "customer_type": "Company",
				"customer_group": CUSTOMER_FAMILIES[family]["group"] if family else CUSTOMER_GROUP,
				"territory": TERRITORY, "disabled": 0,
				"payment_terms": term_name, "website": clean_website(r[20]) or None,
				"preferred_ship_via": s(r[18]) or None,
				"sales_team": [{"sales_person": rep, "allocated_percentage": 100}] if rep else [],
			}
			if s(r[1]).lower() == "archived":
				report["archived_loaded_active"].append(name)
			if s(r[21]):
				notes_extra[name].append(s(r[21]))
		else:
			report["location_rows_merged"].append({"row": name, "parent": parent})
			report["location_map"][name] = {"parent": parent, "address_key": None}
			if s(r[21]):
				notes_extra[owner].append(f"{name}: {s(r[21])}")

		# addresses
		ship = (s(r[2]), s(r[3]), s(r[4]), norm_zip(r[5], s(r[6]) or "US"), s(r[6]) or "US")
		bill = (s(r[7]), s(r[8]), s(r[9]), norm_zip(r[10], s(r[11]) or "US"), s(r[11]) or "US")
		label = name.split(" - ", 1)[1].strip() if parent else name
		ship_ok = bool(ship[0] and ship[1])
		bill_ok = bool(bill[0] and bill[1])
		same = ship_ok and bill_ok and ship == bill

		def addr(kind, a, is_ship, is_bill):
			country = COUNTRIES.get(a[4])
			if not country:
				report["unknown_country"].append({"customer": name, "value": a[4]})
				return
			address_count[owner] += 1
			if parent:
				report["location_map"][name]["address_key"] = f"wb:{name}:{kind}"
			out["Address"].append({
				"nortek_source_key": f"wb:{name}:{kind}", "address_title": label,
				"address_type": "Shipping" if is_ship else "Billing",
				"address_line1": a[0][:140], "city": a[1], "state": a[2] or None, "pincode": a[3] or None,
				# Only the parent's own addresses are preferred; Frappe allows one preferred of each per customer.
				"country": country, "is_shipping_address": int(is_ship and not parent),
				"is_primary_address": int(is_bill and not parent),
				"links": [{"link_doctype": "Customer", "link_name": owner}],
			})

		if same:
			addr("main", ship, True, True)
		else:
			if ship_ok:
				addr("ship", ship, True, False)
			elif ship[0]:
				notes_extra[owner].append(f"Ship-to from workbook (no city): {ship[0]}")
				report["address_missing_city"].append({"customer": name, "kind": "ship"})
			if bill_ok and not parent:
				addr("bill", bill, False, True)
			elif parent and bill[0]:
				report["location_bill_to_dropped"].append(name)
			elif bill[0]:
				notes_extra[owner].append(f"Bill-to from workbook (no city): {bill[0]}")
				report["address_missing_city"].append({"customer": name, "kind": "bill"})

		# contacts
		people = []
		if s(r[12]):
			people.append(("main", s(r[12]), s(r[15]), s(r[14]), s(r[13])))
		elif s(r[15]) or s(r[14]):
			people.append(("main", s(r[15]) or name, s(r[15]), s(r[14]), s(r[13])))
		if s(r[16]):
			others, leftover = parse_other_contacts(s(r[16]))
			for i, (n, e) in enumerate(others, 1):
				people.append((f"other{i}", n, e, "", ""))
			if leftover:
				notes_extra[owner].append("Other contacts: " + "; ".join(leftover))
				report["other_contacts_to_notes"].append({"customer": name, "text": "; ".join(leftover)})
		for key, full, email, phone, title in people:
			phone, phone_note = clean_phone(phone)
			if phone_note:
				notes_extra[owner].append(f"Phone note for {full}: {phone_note}")
				report["phone_notes"].append({"customer": name, "text": phone_note})
			fkey = (family, full.lower(), (email or "").lower()) if family else None
			if fkey in family_contacts:
				family_contacts[fkey]["links"].append({"link_doctype": "Customer", "link_name": owner})
				report["dropped_contact_keys"].append(f"wb:{name}:{key}")
				continue
			first, last = split_name(full)
			c = {"nortek_source_key": f"wb:{name}:{key}", "first_name": first[:140], "last_name": last or None,
				"designation": title or None, "is_primary_contact": int(key == "main" and not parent),
				"email_ids": [{"email_id": email, "is_primary": 1}] if email and EMAIL_RE.fullmatch(email) else [],
				"phone_nos": [{"phone": phone, "is_primary_phone": 1}] if phone else [],
				"links": [{"link_doctype": "Customer", "link_name": owner}]}
			if email and not EMAIL_RE.fullmatch(email):
				report["bad_email"].append({"customer": name, "value": email})
			out["Contact"].append(c)
			if fkey:
				family_contacts[fkey] = c

	for parent, div_rows in family_rows.items():
		f = CUSTOMER_FAMILIES[parent]
		out["Customer Group"].append({"customer_group_name": f["group"], "parent_customer_group": "All Customer Groups",
			"is_group": 0})
		first = customers[s(div_rows[0][0])]
		customers.setdefault(parent, {**first, "customer_name": parent, "website": first.get("website"),
			"sales_team": [dict(st) for st in first["sales_team"]]})
		r = div_rows[0]
		bill = (s(r[7]), s(r[8]), s(r[9]), norm_zip(r[10], s(r[11]) or "US"), s(r[11]) or "US")
		if bill[0] and bill[1] and COUNTRIES.get(bill[4]):
			out["Address"].append({
				"nortek_source_key": f"wb:{parent}:bill", "address_title": parent, "address_type": "Billing",
				"address_line1": bill[0][:140], "city": bill[1], "state": bill[2] or None, "pincode": bill[3] or None,
				"country": COUNTRIES[bill[4]], "is_shipping_address": 0, "is_primary_address": 1,
				"links": [{"link_doctype": "Customer", "link_name": parent}]})
		for (fam, _, _), c in family_contacts.items():
			if fam == parent:
				c["links"].append({"link_doctype": "Customer", "link_name": parent})

	# Past Due tab: accounts on hold get the past-due flag (warning on new orders, shipping blocked).
	# Cleared rows stay in the tab as history; they load with the flag off.
	if "Past Due" in wb.sheetnames:
		for r in rows(wb, "Past Due"):
			row_name = s(r[0])
			target = report["location_map"].get(row_name, {}).get("parent") or row_name
			if target not in customers:
				report["past_due_unmatched"].append(row_name)
				continue
			cleared = bool(r[4]) or s(r[5]).lower() == "cleared"
			added = r[1].strftime("%m-%d-%Y") if hasattr(r[1], "strftime") else s(r[1])
			note = " ".join(x for x in (f"Added {added}" if added else "", f"by {s(r[2])}." if s(r[2]) else "",
				s(r[3])) if x).strip()
			customers[target]["nortek_past_due"] = 0 if cleared else 1
			if not cleared:
				customers[target]["nortek_past_due_note"] = note or None
				if target not in report["past_due"]:
					report["past_due"].append(target)

	for name, c in customers.items():
		c["customer_details"] = "\n".join(notes_extra.get(name, [])) or None
		out["Customer"].append(c)
	out["Payment Terms Template"] = [
		{"template_name": t, "terms": [{"invoice_portion": 100, "due_date_based_on": "Day(s) after invoice date",
			"credit_days": d}]} for t, d in sorted(terms_seen.items())]
	out["Sales Person"] = [{"sales_person_name": n, "parent_sales_person": SALES_PARENT, "is_group": 0, "enabled": 1}
		for n in sorted(reps_seen)]

	# ---- items -----------------------------------------------------------------
	products = {}
	for r in rows(wb, "Products"):
		products[s(r[0])] = {"short": s(r[1]), "desc": s(r[2])}
	stock_price = {s(r[1]): {"short": s(r[0]), "desc": s(r[2])} for r in rows(wb, "Stock Price") if s(r[1])}
	# The 50 lb per-lb price is the list price; the 25 and 5 lb tiers are Pricing Rules (setup/selling.py).
	for r in rows(wb, "Stock Price"):
		if s(r[1]) and isinstance(r[3], (int, float)):
			out["Item Price"].append({"item_code": s(r[1]), "price_list": PRICE_LIST, "uom": STOCK_UOM,
				"price_list_rate": float(r[3])})
	inv_codes = {}
	for r in inventory_rows(wb):
		code = s(r[2])
		if not code:
			continue
		inv_codes.setdefault(code, {"short": s(r[1]), "desc": s(r[3])})
	extra = {}
	for sheet, ci, di in (("Sales Orders", 4, 5), ("Shipments", 3, 4)):
		for r in wb[sheet].iter_rows(min_row=4, values_only=True):
			code = s(r[ci]) if len(r) > ci else ""
			if code and code not in products:
				extra.setdefault(code, {"short": "", "desc": s(r[di]), "source": sheet})
	for code, v in inv_codes.items():
		if code not in products:
			extra.setdefault(code, {**v, "source": "Inventory"})
	# Tom, Dec 8: a code on the Stock Price tab but not the Products tab (e.g. S5VD39) still goes in the catalog.
	for code, v in stock_price.items():
		if code not in products:
			extra.setdefault(code, {**v, "source": "Stock Price"})
	report["codes_not_on_products_tab"] = sorted(extra)

	for code in sorted(set(products) | set(extra)):
		src = products.get(code) or extra[code]
		desc = src["desc"] or stock_price.get(code, {}).get("desc") or inv_codes.get(code, {}).get("desc") or code
		short = src.get("short") or stock_price.get(code, {}).get("short") or inv_codes.get(code, {}).get("short")
		parsed = parse(code).parsed
		physical = parsed or code in inv_codes
		if parsed:
			group = "Stock Color" if code in stock_price else "Custom Color"
		else:
			group = "Other"
			report["unparsed_codes"].append(code)
		out["Item"].append({
			"item_code": code, "item_name": desc[:140], "description": desc, "item_group": group,
			"stock_uom": STOCK_UOM, "is_stock_item": int(physical), "has_batch_no": int(physical),
			"include_item_in_manufacturing": 0, "short_code": short or None,
		})

	# ---- lots (Tom, Dec 10: load the Inventory tab's lots into their bins, $0 cost) ----------
	# One record per lot. A lot split over two places has a row per place. A lot number that two products
	# share gets the product code added for the second product (ERP lot numbers are unique).
	out["Lot"] = lot_records(inventory_rows(wb), INVENTORY_COLS, report)

	# ---- returns (Tom, Dec 8: move the Returns tab into the ERP) ----------------
	def fmt(v):
		return v.strftime("%m-%d-%Y") if hasattr(v, "strftime") else s(v)

	if "Returns" in wb.sheetnames:
		for r in rows(wb, "Returns"):
			r = tuple(r) + (None,) * 20  # tolerate a narrower sheet
			claim = s(r[0])
			if not claim.upper().startswith("RMA-"):
				continue
			cust_name = s(r[2])
			target = report["location_map"].get(cust_name, {}).get("parent") or cust_name
			target = RETURN_CUSTOMER_ALIASES.get(target.lower(), target)
			match = target if target in customers else next(
				(n for n in customers if n.lower() == target.lower()), None)
			notes = [s(r[18])] if s(r[18]) else []
			if not match:
				report["returns_customer_unmatched"].append({"claim": claim, "customer": cust_name})
			out["Return Claim"].append({
				"name": claim, "date_opened": r[1].date().isoformat() if hasattr(r[1], "date") else None,
				"customer": match, "customer_text": None if match else cust_name, "po_invoice": s(r[3]) or None, "sales_order": s(r[4]) or None,
				"item_code": s(r[5]) or None, "lot_no": s(r[6]) or None,
				"qty_affected": r[7] if isinstance(r[7], (int, float)) else None,
				"issue_category": s(r[8]) or None, "description": s(r[9]) or None,
				"replacement_sent": s(r[10]).upper() if s(r[10]).upper() in ("YES", "NO") else None,
				"return_received": fmt(r[11]) or None, "root_cause": s(r[12]) or None,
				"corrective_action": s(r[13]) or None, "disposition": s(r[14]) or None,
				"date_closed": r[15].date().isoformat() if hasattr(r[15], "date") else None,
				"notes": "\n".join(notes) or None,
			})

	report["counts"] = {k: len(v) for k, v in out.items()}
	return out, dict(report)


def main(argv):
	if len(argv) != 3:
		sys.exit(__doc__)
	out, report = build(argv[1])
	d = Path(argv[2])
	d.mkdir(parents=True, exist_ok=True)
	for doctype, recs in out.items():
		(d / f"{doctype.lower().replace(' ', '_')}.json").write_text(json.dumps(recs, indent=1, default=str))
	(d / "report.json").write_text(json.dumps(report, indent=1, default=str))
	print(json.dumps(report["counts"]))
	print({k: len(v) for k, v in report.items() if k != "counts"})


if __name__ == "__main__":
	main(sys.argv)
