import warehouses


def test_build():
	recs = warehouses.build([
		{"locationCode": "R1-1", "description": "Main Warehouse / Finished Goods Storage", "type": "bin", "status": "active"},
		{"locationCode": "B2-1 / B8 Floor ", "description": "", "type": "bin", "status": "active"},
		{"locationCode": "QC (WC)", "description": None, "type": "workCenter", "status": "active"},
	])
	by = {r["name"]: r for r in recs}
	assert by["R1-1 - NPCL"]["parent_warehouse"] == "Main Warehouse - NPCL"
	assert by["Main Warehouse - NPCL"]["is_group"] == 1
	assert by["B2-1 / B8 Floor - NPCL"]["parent_warehouse"] == "Other Locations - NPCL"
	assert "QC (WC) - NPCL" not in by
