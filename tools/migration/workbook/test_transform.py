"""Runs without Frappe: python -m pytest tools/migration/workbook"""

import openpyxl

import transform

CUST_HDR = ["Customer Name", "Status", "Ship-To Street", "Ship City", "Ship State", "Ship ZIP", "Ship Country",
	"Bill-To Street", "Bill City", "Bill State", "Bill ZIP", "Bill Country", "Main Contact", "Title", "Phone",
	"Email", "Other Contacts", "Payment Terms", "Preferred Ship Via", "Sales Rep", "Website", "Notes"]


def _sheet(wb, name, header, data):
	ws = wb.create_sheet(name)
	ws.append([name])
	ws.append(["help text"])
	ws.append(header)
	for row in data:
		ws.append(row)


def _workbook(tmp_path):
	wb = openpyxl.Workbook()
	wb.remove(wb.active)
	_sheet(wb, "Customers", CUST_HDR, [
		["Acme Coating", "Archived", "1 Main St", "Rome", "NY", "3440", "US", "1 Main St", "Rome", "NY", "3440", "US",
		 "Jane Q Doe", "Buyer", "315-555-0100", "jane@acme.test", "Bob <bob@acme.test>; call Kelly", "NET 30", None,
		 "Tom Chea", None, "Good customer"],
		["Acme Coating - Utica", "Active", "2 Side St", "Utica", "NY", "13501", "US", "PO Box 9", None, None, None,
		 None, None, None, None, None, None, "ACH", None, None, None, None],
		["Bolt Works", "Active", "3 Elm St", "Rome", "NY", "13440", "US", None, None, None, None, None,
		 None, None, None, None, None, "ACH", None, None, None, None],
		["Cog Co", "Active", "4 Oak St", "Rome", "NY", "13440", "US", None, None, None, None, None,
		 None, None, None, None, None, "Payment in Advance", None, None, None, None],
		*[[f"Mid-West Innovators, Inc. - {d}", "Active", f"{i} Shop Rd", "Alpena", "MI", "49707", "US", "P.O. BOX 1031",
		   "Alpena", "MI", "49707", "US", "Jessi Reed", None, None, "jessi@mwi.test", None, "Net 30", None,
		   "Borin Keith", None, None] for i, d in enumerate(["Husky Products", "Pike MFG. Corp"], 1)],
	])
	_sheet(wb, "Past Due", ["Customer", "Date Added", "Added By", "Notes", "Cleared Date", "Status"], [
		["Bolt Works", None, "Tom", "DO NOT SHIP", None, None],
		["Cog Co", None, "Tom", None, "12-01-2026", "Cleared"],
		["Nobody Inc", None, "Tom", None, None, None]])
	_sheet(wb, "Products", ["Product Code", "Short Code", "Description"], [
		["S0SW23", "W023", "White"], ["CUSTOM", None, "Custom - no product code yet"]])
	_sheet(wb, "Stock Price", ["Short Code", "Product Code", "Description", "50 LB - PER LB"],
		[["W023", "S0SW23", "White", 12.5], ["D039", "S5VD39", "Bronze Vein", 14.0]])
	_sheet(wb, "Returns", ["Claim ID", "Date Opened", "Customer", "PO / Invoice #", "Sales Order", "Product Code",
		"Lot No.", "Qty", "Issue Category", "Description", "Replacement Sent", "Return Received", "Root Cause",
		"Corrective Action", "Disposition", "Date Closed", "Status", "Days Open", "Notes"], [
		["RMA-2026-001", None, "Bolt Works", "Verbal", "SO1206", "S0SW23", "SD26149D", 88, "Clumpy", "clumps", "yes",
		 None, None, None, None, None, "Open", 3, "call back"],
		["RMA-2026-002", None, "Unknown Shop", None, None, None, None, None, None, None, None, None, None, None,
		 None, None, None, None, None]])
	_sheet(wb, "Inventory", ["Type", "Short Code", "Product Code", "Description", "Lot No", "Box Size (lb)",
		"Full Boxes", "Partial (lb)", "Total (lb)", "Location", "Reserved For", "Notes"], [
		["S", "B020", "P9SB20", "Black", "SD26106D", 50, 2, 10, 110, "B3-4/R6 FLOOR", "GUNDERLIN", "top shelf"],
		[None, "B020", "P9SB20", "Black", "SD26106D", 50, 1, 0, 50, "R6 FLOOR", None, None],
		["S", "W023", "S0SW23", "White", "SD26106D", 50, 1, 0, 50, "R7 WALL", None, None],
		["D", "B020", "P9SB20", "Black", "SD25001A", 44, 0, 0, 0, "B1-1", None, None]])
	_sheet(wb, "Sales Orders", ["Date", "SO #", "Customer", "PO", "Product Code", "Desc"],
		[[None, "SO1", "Acme Coating", "1", "H1ST130", "Ivory"]])
	_sheet(wb, "Shipments", ["Ship Date", "SO #", "Customer", "Product Code", "Description"], [])
	p = tmp_path / "wb.xlsx"
	wb.save(p)
	return p


def test_build(tmp_path):
	out, report = transform.build(_workbook(tmp_path))
	cust = {c["customer_name"]: c for c in out["Customer"]}
	mw = "Mid-West Innovators, Inc."
	assert set(cust) == {"Acme Coating", "Bolt Works", "Cog Co", mw, f"{mw} - Husky Products",
		f"{mw} - Pike MFG. Corp"}  # the location row folds into its parent (Tom, Dec 7)
	assert cust["Acme Coating"]["disabled"] == 0  # archived comes over active
	assert cust["Acme Coating"]["payment_terms"] == "Net 30"
	assert cust["Acme Coating"]["sales_team"][0]["sales_person"] == "Tom Chea"
	assert "call Kelly" in cust["Acme Coating"]["customer_details"]
	assert "Payment terms in workbook" not in cust["Acme Coating"]["customer_details"]
	assert cust["Bolt Works"]["payment_terms"] == "Net 30"  # ACH -> Net 30 (Tom, Dec 7)
	assert cust["Cog Co"]["payment_terms"] == "Due on Receipt"  # Payment in Advance -> Due on Receipt
	assert "PO Box 9" not in cust["Acme Coating"]["customer_details"]  # the location's bill-to is dropped

	addrs = {a["nortek_source_key"]: a for a in out["Address"]}
	assert addrs["wb:Acme Coating:main"]["pincode"] == "03440"
	assert addrs["wb:Acme Coating:main"]["country"] == "United States"
	assert addrs["wb:Acme Coating:main"]["is_shipping_address"] == 1
	loc = addrs["wb:Acme Coating - Utica:ship"]
	assert loc["address_title"] == "Utica" and loc["links"] == [{"link_doctype": "Customer", "link_name": "Acme Coating"}]
	assert (loc["is_shipping_address"], loc["is_primary_address"]) == (0, 0)
	assert "wb:Acme Coating - Utica:bill" not in addrs
	assert report["location_map"] == {"Acme Coating - Utica": {"parent": "Acme Coating",
		"address_key": "wb:Acme Coating - Utica:ship"}}

	contacts = {c["nortek_source_key"]: c for c in out["Contact"]}
	assert contacts["wb:Acme Coating:main"]["first_name"] == "Jane Q"
	assert contacts["wb:Acme Coating:other1"]["email_ids"][0]["email_id"] == "bob@acme.test"

	# Mid-West: divisions stay customers in a family group, plus a parent (Tom, Dec 7)
	assert {cust[n]["customer_group"] for n in cust if n.startswith(mw)} == {"Mid-West Innovators"}
	assert cust[mw]["payment_terms"] == "Net 30" and cust[mw]["sales_team"][0]["sales_person"] == "Borin Keith"
	assert addrs[f"wb:{mw}:bill"]["is_primary_address"] == 1
	assert addrs[f"wb:{mw} - Pike MFG. Corp:ship"]["links"][0]["link_name"] == f"{mw} - Pike MFG. Corp"
	jessi = [c for c in out["Contact"] if c["first_name"] == "Jessi"]
	assert len(jessi) == 1
	assert {l["link_name"] for l in jessi[0]["links"]} == {mw, f"{mw} - Husky Products", f"{mw} - Pike MFG. Corp"}
	assert report["dropped_contact_keys"] == [f"wb:{mw} - Pike MFG. Corp:main"]
	assert report["customer_aliases"] == {"Mid-West Innovators": mw}
	assert out["Customer Group"] == [{"customer_group_name": "Mid-West Innovators",
		"parent_customer_group": "All Customer Groups", "is_group": 0}]

	# Past Due tab (Tom, Dec 8): open rows flag the customer; cleared rows load with the flag off.
	assert cust["Bolt Works"]["nortek_past_due"] == 1 and "DO NOT SHIP" in cust["Bolt Works"]["nortek_past_due_note"]
	assert cust["Cog Co"]["nortek_past_due"] == 0
	assert "nortek_past_due" not in cust["Acme Coating"]
	assert report["past_due_unmatched"] == ["Nobody Inc"]

	assert out["Item Price"] == [{"item_code": "S0SW23", "price_list": "Standard Selling", "uom": "lbs",
		"price_list_rate": 12.5}, {"item_code": "S5VD39", "price_list": "Standard Selling", "uom": "lbs",
		"price_list_rate": 14.0}]
	claims = {c["name"]: c for c in out["Return Claim"]}
	assert claims["RMA-2026-001"]["customer"] == "Bolt Works" and claims["RMA-2026-001"]["replacement_sent"] == "YES"
	assert claims["RMA-2026-001"]["lot_no"] == "SD26149D" and claims["RMA-2026-001"]["notes"] == "call back"
	assert (claims["RMA-2026-002"]["customer"], claims["RMA-2026-002"]["customer_text"]) == (None, "Unknown Shop")

	items = {i["item_code"]: i for i in out["Item"]}
	assert set(items) == {"S0SW23", "CUSTOM", "P9SB20", "H1ST130", "S5VD39"}
	assert items["S0SW23"]["item_group"] == "Stock Color" and items["S0SW23"]["short_code"] == "W023"
	assert items["H1ST130"]["item_group"] == "Custom Color"
	assert items["CUSTOM"]["item_group"] == "Other" and items["CUSTOM"]["is_stock_item"] == 0
	assert "nortek_product_type" not in items["P9SB20"] and items["P9SB20"]["has_batch_no"] == 1
	assert sorted(report["codes_not_on_products_tab"]) == ["H1ST130", "P9SB20", "S5VD39"]
	assert {t["template_name"] for t in out["Payment Terms Template"]} == {"Net 30", "Due on Receipt"}
	assert items["S0SW23"]["stock_uom"] == "lbs"
	# Lots (Tom, Dec 10): split rows make one lot, a shared lot number gets the code added, 0 lb is skipped,
	# Reserved For is only a note, and the Type column doesn't matter.
	lots = {l["batch_id"]: l for l in out["Lot"]}
	assert set(lots) == {"SD26106D", "SD26106D-S0SW23"}
	black = lots["SD26106D"]
	assert (black["item"], black["manufacturing_date"], black["full_boxes"], black["partial_lb"]) == (
		"P9SB20", "2026-04-16", 3, 10)
	assert black["places"] == [{"location": "B3-4/R6 FLOOR", "qty": 110.0}, {"location": "R6 FLOOR", "qty": 50.0}]
	assert black["notes"] == ["Reserved For: GUNDERLIN", "top shelf"]
	assert lots["SD26106D-S0SW23"]["manufacturing_date"] == "2026-04-16"
	assert report["lots_empty_skipped"] == ["SD25001A"]
	# On the Stock Price tab only (Tom, Dec 8): still loaded, as a stock color.
	assert (items["S5VD39"]["item_group"], items["S5VD39"]["short_code"], items["S5VD39"]["item_name"]) == (
		"Stock Color", "D039", "Bronze Vein")


def test_return_customer_alias(tmp_path, monkeypatch):
	from nortek_erp.nortek_migration import workbook

	monkeypatch.setitem(workbook.RETURN_CUSTOMER_ALIASES, "unknown shop", "Cog Co")
	out, _ = transform.build(_workbook(tmp_path))
	claims = {c["name"]: c for c in out["Return Claim"]}
	assert (claims["RMA-2026-002"]["customer"], claims["RMA-2026-002"]["customer_text"]) == ("Cog Co", None)


def test_clean_phone_and_website():
	assert transform.clean_phone("516-442-3340 x 102") == ("516-442-3340", "x 102")
	assert transform.clean_phone("(603) 329-4259") == ("(603) 329-4259", "")
	assert transform.clean_phone("call Bob") == ("", "call Bob")
	assert transform.clean_phone("315 555 0100 / 315 555 0101") == ("315 555 0100", "/ 315 555 0101")
	assert transform.clean_phone("3155550100315555010131555501023") == ("", "3155550100315555010131555501023")
	assert transform.clean_website("https://x.test/?gclid=abc") == "https://x.test/"


def test_lot_helpers():
	import datetime

	from nortek_erp.nortek_stock.lots import UNASSIGNED, lot_date, resolve_location

	assert lot_date("SD26106D") == datetime.date(2026, 4, 16)
	assert lot_date("sd25024l") == datetime.date(2025, 1, 24)
	assert lot_date("SD2193C") is None and lot_date("NFPE00A1") is None and lot_date("SD26400A") is None
	bins = {"B3-4": "B3-4 - NPCL", "R6 FLOOR": "R6 FLOOR - NPCL", "R11-1 QC": "R11-1 QC - NPCL",
		UNASSIGNED: "UNASSIGNED - NPCL"}
	assert resolve_location("B3-4", bins) == ("B3-4 - NPCL", True)
	assert resolve_location("r6floor", bins) == ("R6 FLOOR - NPCL", True)
	assert resolve_location("FLOOR R6", bins) == ("R6 FLOOR - NPCL", True)
	assert resolve_location("B3-4/R6 FLOOR", bins) == ("B3-4 - NPCL", False)
	assert resolve_location("11-1QC", bins) == ("R11-1 QC - NPCL", True)
	assert resolve_location("", bins) == (UNASSIGNED, False)
	assert resolve_location("NOWHERE", bins) == (UNASSIGNED, False)


def test_opening_chunks_keep_a_product_together(monkeypatch):
	import sys
	import types

	monkeypatch.setitem(sys.modules, "frappe", types.SimpleNamespace(utils=types.SimpleNamespace(nowdate=None)))
	monkeypatch.setitem(sys.modules, "frappe.utils", sys.modules["frappe"].utils)
	from nortek_erp.nortek_stock import opening

	monkeypatch.setattr(opening, "CHUNK", 2)
	rows = [("A", "B1", 1, "L1"), ("A", "B2", 1, "L2"), ("A", "B1", 1, "L3"), ("B", "B1", 1, "L4"), ("C", "B1", 1, "L5")]
	chunks = list(opening._chunks(rows))
	assert [[r[0] for r in c] for c in chunks] == [["A", "A", "A"], ["B", "C"]]


def test_stock_tab(tmp_path):
	"""The STOCK tab of the Dec 17 inventory file: Qty Stock, then Box Size, Full Box, Partial."""
	from nortek_erp.nortek_migration import workbook

	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = "STOCK"
	ws.append([None, None, "CODE", "Description", "Lot No", "Qty Stock", "Box Size", "Full Box", "Partial",
		"Location", "CUSTOMER", "NOTES"])
	ws.append(["S", "A004", "P9SA4", "Sparkle Silver", "SD26068A", 343.4, 50, 6, 43.4, "B3-4", None, None])
	ws.append(["S", "A004", "P9SA4", "Sparkle Silver", "sd25024l", 44, 44, 1, 0, "B3-4/R6 FLOOR", "GUNDERLIN", "x"])
	ws.append([None, None, "P9SA6", "Sparkle Silver", "SD16099C", 0, 50, 0, 0, "R2-2", None, None])
	path = tmp_path / "inv.xlsx"
	wb.save(path)
	lots, report = workbook.build_stock(path)
	by = {l["batch_id"]: l for l in lots}
	assert set(by) == {"SD26068A", "SD25024L"}
	a = by["SD26068A"]
	assert (a["item"], a["box_size"], a["full_boxes"], a["partial_lb"], a["places"]) == (
		"P9SA4", 50, 6, 43.4, [{"location": "B3-4", "qty": 343.4}])
	assert by["SD25024L"]["notes"] == ["Reserved For: GUNDERLIN", "x"]
	assert report["lots_empty_skipped"] == ["SD16099C"]
