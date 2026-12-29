"""Runs without Frappe: python -m pytest tools/migration/workbook"""

import datetime
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from nortek_erp.nortek_migration import history  # noqa: E402

D = datetime.datetime
SO_HDR = ["Date", "SO #", "Customer", "Customer PO", "Product Code", "Product Description", "Quantity (lb)",
	"Price ($/lb)", "Total", "Item Type", "Availability", "Status", "Ship Date", "Notes", "Due Date", "Shipped (lb)",
	"Left to Ship (lb)", "Line #"]
SHIP_HDR = ["Ship Date", "SO #", "Customer", "Product Code", "Description", "Lot No", "Qty (lb)", "Price ($/lb)",
	"Ship Method", "Tracking #", "BOL #", "Freight Cost", "Freight Billed", "Notes", "Line Total"]


def _sheet(wb, name, header, data):
	ws = wb.create_sheet(name)
	ws.append([name])
	ws.append(["help text"])
	ws.append(header)
	for row in data:
		ws.append(row)


def _line(so, customer, code, qty, status, shipped=0, date=D(2026, 12, 1), due=D(2026, 12, 10), price=10.0, note=None):
	return [date, so, customer, "PO-1", code, "desc", qty, price, qty * price, "Stock Item", "", status, None, note,
		due, shipped, qty - shipped, 1]


def _workbook(tmp_path):
	wb = openpyxl.Workbook()
	wb.remove(wb.active)
	_sheet(wb, "Sales Orders", SO_HDR, [
		_line("SO10", "Acme Coating", "S0SW23", 100, "Fulfilled", 60),
		_line("SO10", "Acme Coating", "S0SB2", 50, "Cancelled"),
		_line("SO11", "acme coating", "S0SW23", 300, "Partially Fulfilled", 120.5),
		_line("SO11", "acme coating", "E0SB2", 25, "Cancelled"),
		_line("SO11", "acme coating", "E0SB2", 0, "Unfulfilled"),
		_line("SO12", "Acme Coating - Utica", "S0SW23", 40, "Unfulfilled", due=D(2026, 11, 1), note="PICK UP"),
		_line("SO13", "Midwest Husky", "S0SW23", 40, "Fulfilled"),
		_line("SO14", "Nobody Inc", "S0SW23", 40, "Fulfilled"),
		["not", "a", "line"],
	])
	_sheet(wb, "Shipments", SHIP_HDR, [
		[D(2026, 12, 2), "SO10", "Acme Coating", "S0SW23", "White", "sd26330a", 60, 10, "UPS/COLLECT", "1Z1", "SO10-1",
		 12.5, 15, None, 600],
		[D(2026, 12, 2), "SO10", "Acme Coating", "S0SW23", "White", "sd26330a", 60, 10, "UPS/COLLECT", "1Z1", "SO10-1",
		 None, None, None, 600],
		[D(2026, 1, 5), None, "OLD NAME INC", "S0SW23", "White", None, 10, 10, "PICK UP", None, None, None, None, None, 100],
	])
	path = tmp_path / "wb.xlsx"
	wb.save(path)
	return path


def _load(tmp_path):
	return history.load(_workbook(tmp_path), ["Acme Coating", "Mid-West Innovators, Inc."],
		aliases={"Midwest Husky": "Mid-West Innovators, Inc."},
		location_map={"Acme Coating - Utica": {"parent": "Acme Coating", "address_key": "wb:Acme Coating - Utica:ship"}})


def test_orders(tmp_path):
	orders, _, report = _load(tmp_path)
	by = {o["name"]: o for o in orders}
	assert sorted(by) == ["SO10", "SO11", "SO12", "SO13"]
	# Every line done or cancelled: history (closed); fulfilled lines count as fully shipped.
	assert not by["SO10"]["is_open"]
	assert [(ln["item_code"], ln["delivered_qty"]) for ln in by["SO10"]["lines"]] == [("S0SW23", 100), ("S0SB2", 0)]
	# Open order: shipped lbs counted, cancelled and zero lines left out, customer matched in any letter case.
	assert by["SO11"]["is_open"] and by["SO11"]["customer"] == "Acme Coating"
	assert [(ln["qty"], ln["delivered_qty"]) for ln in by["SO11"]["lines"]] == [(300, 120.5)]
	assert {r["code"] for r in report["cancelled_line_left_out"]} == {"E0SB2"}
	assert report["line_zero_qty"][0]["so"] == "SO11"
	# A location row ships to its address on the parent; a due date before the order date moves up to it.
	assert (by["SO12"]["customer"], by["SO12"]["address_key"]) == ("Acme Coating", "wb:Acme Coating - Utica:ship")
	assert by["SO12"]["lines"][0]["delivery_date"] == datetime.date(2026, 12, 1)
	assert by["SO12"]["lines"][0]["note"] == "PICK UP"
	assert by["SO13"]["customer"] == "Mid-West Innovators, Inc."
	# Unknown customers are reported with suggestions, never guessed.
	assert report["unmatched_names"][0]["customer"] == "Nobody Inc"


def test_confirmed_matches(tmp_path):
	orders, _, _ = history.load(_workbook(tmp_path), ["Acme Coating", "Nobody Incorporated"],
		matches={"Nobody Inc": "Nobody Incorporated"})
	assert {o["name"]: o["customer"] for o in orders}["SO14"] == "Nobody Incorporated"


def test_shipments(tmp_path):
	_, ships, report = _load(tmp_path)
	assert len(ships) == 3
	# Two identical rows stay two rows, with different keys that don't change between runs.
	assert ships[0]["source_key"] != ships[1]["source_key"]
	assert ships[0]["source_key"] == _load(tmp_path)[1][0]["source_key"]
	assert (ships[0]["lot_no"], ships[0]["bol_no"], ships[0]["freight_cost"]) == ("SD26330A", "SO10-1", 12.5)
	assert ships[2]["customer"] is None and ships[2]["customer_name"] == "OLD NAME INC"
	assert report["shipments_unmatched_customer"] == ["OLD NAME INC"]


def test_confirmed_match_works_both_ways():
	# Dev/prod may still hold the older spelling of a renamed customer.
	m = history.CustomerMatcher(["Daniels Signs, Inc."], matches={"Daniels Signs, Inc.": "Daniels Sign Company"})
	assert m("Daniels Sign Company") == ("Daniels Signs, Inc.", None)
	m = history.CustomerMatcher(["Daniels Sign Company"], matches={"Daniels Signs, Inc.": "Daniels Sign Company"})
	assert m("Daniels Signs, Inc.") == ("Daniels Sign Company", None)
