"""Order history from the read-only Sales Order workbook (Phase 6, Tom Dec 28).

Pure Python (no Frappe import), so it can be tested without a site. It reads two tabs:
- Sales Orders: one row per order line -> one Sales Order per SO #. Orders where every line is Fulfilled or
  Cancelled are history (loaded submitted and Closed). Orders with an Unfulfilled, Partially Fulfilled or Requested
  line stay open, with each line's shipped lbs already counted, so only what's left is to ship.
- Shipments: one row per product line shipped -> a Shipment Log record (lot, tracking #, BOL #, freight).
No Delivery Notes are made, so history never touches stock (CLAUDE.md).

Customers are matched by exact name, then letter case, then the customer families and the folded
"Customer - Location" rows (which ship to that location's address). Names that still don't match are reported with
the closest customers so Tom can say which one; they are never guessed.
"""

import collections
import datetime
import difflib
import hashlib
import re

import openpyxl

OPEN = {"Unfulfilled", "Partially Fulfilled", "Requested"}
CANCELLED = "Cancelled"
FULFILLED = "Fulfilled"
SO_RE = re.compile(r"^SO\d+$", re.IGNORECASE)
# Sales Orders tab columns (0-based), header on row 3.
SO_COLS = {"date": 0, "so": 1, "customer": 2, "po": 3, "code": 4, "desc": 5, "qty": 6, "price": 7, "status": 11,
	"ship_date": 12, "notes": 13, "due": 14, "shipped": 15, "line": 17}
# Shipments tab columns (0-based), header on row 3.
SHIP_COLS = {"date": 0, "so": 1, "customer": 2, "code": 3, "desc": 4, "lot": 5, "qty": 6, "price": 7, "method": 8,
	"tracking": 9, "bol": 10, "freight": 11, "billed": 12, "notes": 13, "total": 14}
# Workbook spellings Tom confirmed for a customer (workbook name -> ERP customer or location row). Add to this,
# never guess. Tom, Dec 28: the 14 matches in /mnt/project-files/phase-6/customer-matches-to-confirm.csv.
# Still open: TROJAN POWDER COATING, Armstrong World Industries, Aluminox Manufacturing - LAUDERDALE LAKES.
CUSTOMER_MATCHES = {
	"TYMETAL - Tymetal Corp": "Tymetal Corporation",
	"TYMETAL": "Tymetal Corporation",
	"LeAtelier Paris - LeAtelier Paris Haute Design, LLC": "LeAtelier Paris:L'atelier Paris Haute Design, LLC",
	"Alpha Processing": "Alpha Processing CO Inc.",
	"Giering Metal Finishing, Inc. - Hamden": "Giering Metal Finishing, Inc. - Hamden Plant",
	"Peerless Coating LLC - Hawthorne 2": "Peerless Coating LLC",
	"VM Choppy & Sons., LLC.": "VM Choppy & Sons",
	"Arsenal New York - Send Panels Location": "Arsenal New York",
	"Race Metalsmiths": "RACE Metalsmiths, Inc.",
	"ACRO - FAB. LTD": "ACRO - FAB LTD.",
	"Daniels Signs, Inc.": "Daniels Sign Company",
	"Mid-West Innovators, Inc.:Coating Concepts, Inc. - Coating Concepts, Inc": "Mid-West Innovators, Inc. - Coating Concepts, Inc.",
	"Actron": "Actron Engineering",
	"The FSW Group - Durokote Powder": "The FSW Group - Durokote",
}


def s(v):
	if v is None:
		return ""
	if isinstance(v, float) and v.is_integer():
		v = int(v)
	return str(v).strip()


def num(v):
	return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def day(v):
	if isinstance(v, datetime.datetime):
		return v.date()
	if isinstance(v, datetime.date):
		return v
	return None


def so_number(v):
	v = s(v).upper()
	return v if SO_RE.match(v) else None


class CustomerMatcher:
	"""Workbook customer name -> (ERP customer, ship-to address source key or None)."""

	def __init__(self, customers, aliases=None, location_map=None, matches=None):
		self.customers = set(customers)
		self.lower = {c.lower(): c for c in self.customers}
		self.aliases = aliases or {}
		self.locations = location_map or {}
		self.matches = {**CUSTOMER_MATCHES, **(matches or {})}
		# A confirmed match works both ways: the ERP may still hold the older spelling (e.g. dev loaded before
		# a customer was renamed on the Customers tab).
		for a, b in list(self.matches.items()):
			self.matches.setdefault(b, a)

	def __call__(self, name):
		name = s(name)
		if not name:
			return None, None
		for candidate in (name, self.matches.get(name)):
			if not candidate:
				continue
			if candidate in self.customers:
				return candidate, None
			if candidate in self.locations:
				loc = self.locations[candidate]
				return loc["parent"], loc.get("address_key")
			if candidate in self.aliases:
				return self.aliases[candidate], None
			if candidate.lower() in self.lower:
				return self.lower[candidate.lower()], None
		return None, None

	def suggestions(self, name, n=3):
		key = s(name).lower().split(" - ")[0].split(":")[0][:10]
		near = [c for c in sorted(self.customers) if key and key[:8] in c.lower()]
		return (near or difflib.get_close_matches(s(name), sorted(self.customers), n, 0.6))[:n]


def order_rows(wb):
	ws = wb["Sales Orders"]
	for i, r in enumerate(ws.iter_rows(values_only=True), 1):
		if i >= 4 and so_number(r[SO_COLS["so"]]):
			yield i, r


def build_orders(wb, match):
	"""-> (orders, report). Each order: name, date, customer, address_key, po_no, is_open, lines[]."""
	report = collections.defaultdict(list)
	groups = collections.OrderedDict()
	for rowno, r in order_rows(wb):
		groups.setdefault(so_number(r[SO_COLS["so"]]), []).append((rowno, r))
	orders = []
	for so, rows in groups.items():
		first = rows[0][1]
		names = {s(r[SO_COLS["customer"]]) for _, r in rows if s(r[SO_COLS["customer"]])}
		if len(names) > 1:
			report["several_customers"].append({"so": so, "customers": sorted(names), "used": s(first[SO_COLS["customer"]])})
		wb_customer = s(first[SO_COLS["customer"]])
		customer, address_key = match(wb_customer)
		if not customer:
			report["unmatched_customer"].append({"so": so, "customer": wb_customer, "lines": len(rows)})
			continue
		date = day(first[SO_COLS["date"]]) or next((day(r[SO_COLS["date"]]) for _, r in rows if day(r[SO_COLS["date"]])), None)
		statuses = {s(r[SO_COLS["status"]]) for _, r in rows}
		is_open = bool(statuses & OPEN)
		lines = []
		for rowno, r in rows:
			status = s(r[SO_COLS["status"]])
			qty = num(r[SO_COLS["qty"]])
			code = s(r[SO_COLS["code"]])
			if not code:
				report["line_without_code"].append({"so": so, "row": rowno})
				continue
			if qty <= 0:
				report["line_zero_qty"].append({"so": so, "row": rowno, "code": code})
				continue
			if status == CANCELLED and is_open:
				report["cancelled_line_left_out"].append({"so": so, "row": rowno, "code": code})
				continue
			shipped = num(r[SO_COLS["shipped"]])
			if status == FULFILLED:
				delivered = qty  # shipped before the Shipments tab started, or matched there
			elif status == CANCELLED:
				delivered = 0.0
			else:
				delivered = min(shipped, qty)
			due = day(r[SO_COLS["due"]]) or day(r[SO_COLS["ship_date"]]) or date
			if date and due and due < date:
				due = date
			lines.append({"item_code": code, "description": s(r[SO_COLS["desc"]]), "qty": round(qty, 3),
				"rate": num(r[SO_COLS["price"]]), "delivery_date": due, "delivered_qty": round(delivered, 3),
				"status": status, "note": s(r[SO_COLS["notes"]])[:1000], "row": rowno})
		if not lines:
			report["order_without_lines"].append({"so": so})
			continue
		if not date:
			report["order_without_date"].append({"so": so})
			date = min((ln["delivery_date"] for ln in lines if ln["delivery_date"]), default=None)
			if not date:
				continue
		for ln in lines:
			ln["delivery_date"] = ln["delivery_date"] or date
		orders.append({"name": so, "transaction_date": date, "customer": customer, "workbook_customer": wb_customer,
			"address_key": address_key, "po_no": s(first[SO_COLS["po"]])[:140], "is_open": is_open,
			"all_cancelled": statuses == {CANCELLED}, "lines": lines})
	return orders, report


def build_shipments(wb, match):
	"""-> (records, report). Keyed by the row's content plus a running count, so a re-run with a newer file
	updates rows in place and never doubles them."""
	report = collections.defaultdict(list)
	seen = collections.Counter()
	out = []
	ws = wb["Shipments"]
	for i, r in enumerate(ws.iter_rows(values_only=True), 1):
		if i < 4:
			continue
		date = day(r[SHIP_COLS["date"]])
		code = s(r[SHIP_COLS["code"]])
		if not date or not code:
			continue
		so = so_number(r[SHIP_COLS["so"]])
		customer, _ = match(r[SHIP_COLS["customer"]])
		if not customer and s(r[SHIP_COLS["customer"]]):
			report["unmatched_customer"].append(s(r[SHIP_COLS["customer"]]))
		qty = round(num(r[SHIP_COLS["qty"]]), 3)
		base = "|".join([date.isoformat(), so or "", s(r[SHIP_COLS["customer"]]).upper(), code.upper(),
			s(r[SHIP_COLS["lot"]]).upper(), f"{qty:g}", s(r[SHIP_COLS["bol"]]).upper(), s(r[SHIP_COLS["tracking"]])])
		seen[base] += 1
		key = "wbship:" + hashlib.sha1(f"{base}#{seen[base]}".encode()).hexdigest()[:20]
		out.append({"source_key": key, "ship_date": date, "sales_order": so, "customer": customer,
			"customer_name": s(r[SHIP_COLS["customer"]])[:140], "item_code": code, "item_name": s(r[SHIP_COLS["desc"]])[:140],
			"lot_no": s(r[SHIP_COLS["lot"]]).upper() or None, "qty": qty, "rate": num(r[SHIP_COLS["price"]]),
			"amount": num(r[SHIP_COLS["total"]]), "ship_method": s(r[SHIP_COLS["method"]])[:140] or None,
			"tracking_no": s(r[SHIP_COLS["tracking"]])[:140] or None, "bol_no": s(r[SHIP_COLS["bol"]])[:140] or None,
			"freight_cost": num(r[SHIP_COLS["freight"]]) or None, "freight_billed": num(r[SHIP_COLS["billed"]]) or None,
			"notes": s(r[SHIP_COLS["notes"]]) or None})
	report["unmatched_customer"] = sorted(set(report["unmatched_customer"]))
	return out, report


def load(path, customers, aliases=None, location_map=None, matches=None):
	"""Read both tabs. Opens the workbook read-only and never writes to it."""
	wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
	match = CustomerMatcher(customers, aliases, location_map, matches)
	orders, report = build_orders(wb, match)
	shipments, ship_report = build_shipments(wb, match)
	unmatched = collections.Counter()
	for u in report["unmatched_customer"]:
		unmatched[u["customer"]] += u["lines"]
	report["unmatched_names"] = [{"customer": name, "lines": n, "closest": match.suggestions(name)}
		for name, n in unmatched.most_common()]
	report["shipments_unmatched_customer"] = ship_report["unmatched_customer"]
	return orders, shipments, dict(report)
