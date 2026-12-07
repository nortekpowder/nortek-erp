"""Digit warehouse locations (read via the Sutton connector, saved as JSON) -> ERPNext Warehouse records.

Usage: python -I tools/migration/digit/warehouses.py <warehouseLocations.json> <out.json> [company_abbr]

Bins become leaf warehouses grouped by Digit area (the part of the description before " / ").
Work centers are skipped (production is tracked on Batch Tickets, not in warehouses).
"""

import json
import sys

ROOT = "All Warehouses"
OTHER = "Main Warehouse"  # Tom (Dec 7): loose locations live under Main Warehouse
# Frappe rejects names starting with "New Warehouse", and MariaDB names are case-insensitive, so an area
# can't share a name with a bin ("Shipping Desk" vs the SHIPPING DESK bin).
AREA_NAMES = {"New Warehouse": "Raw Materials (New Warehouse)", "Shipping Desk": "Shipping Area"}


COMPANY = "Nortek Powder Coating LLC"


def build(nodes, abbr="NPCL", company=COMPANY):
	groups, bins = {}, []
	for n in nodes:
		if n.get("type") != "bin" or n.get("status") != "active":
			continue
		code = " ".join(n["locationCode"].split())
		area = (n.get("description") or "").split(" / ")[0].strip().title() or OTHER
		if area.upper() == code.upper():
			area = OTHER
		area = AREA_NAMES.get(area, area)
		groups.setdefault(area, {"name": f"{area} - {abbr}", "warehouse_name": area, "is_group": 1, "company": company,
			"parent_warehouse": f"{ROOT} - {abbr}"})
		bins.append({"name": f"{code} - {abbr}", "warehouse_name": code, "is_group": 0, "company": company,
			"parent_warehouse": f"{area} - {abbr}"})
	return sorted(groups.values(), key=lambda g: g["name"]) + sorted(bins, key=lambda b: b["name"])


if __name__ == "__main__":
	data = json.load(open(sys.argv[1]))
	nodes = data.get("warehouseLocations", data).get("nodes", data) if isinstance(data, dict) else data
	recs = build(nodes, sys.argv[3] if len(sys.argv) > 3 else "NPCL")
	json.dump(recs, open(sys.argv[2], "w"), indent=1)
	print(len(recs), "warehouses")
