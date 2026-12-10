"""Lots (ERPNext Batches) for Nortek, Phase 3 (Tom, Dec 10).

Pure helpers (no Frappe) come first so the workbook transform can use them outside a site.
"""

import datetime
import re

LOT_RE = re.compile(r"^SD(\d{2})(\d{3})[A-Z]+$")

# Workbook "Location" text that isn't a bin name as written. Keys are upper-cased and space-collapsed.
LOCATION_ALIASES = {
	"FLOOR R6": "R6 FLOOR", "R6": "R6 FLOOR", "R6/R7 FLOOR": "R6 FLOOR",
	"FLOOR R7": "R7 FLOOR", "BOX R7 FLOOR": "R7 FLOOR",
	"FLOOR R8": "R8 FLOOR",
	"FLOOR R6-1": "R6-1", "R8-2 FLR": "R8-2", "R1-4 TOP": "R1-4", "B5-2 B8FLOOR": "B5-2", "FLOOBR7-1": "BR7-1",
	"FLOOR BR4": "BR4 FLOOR", "BR4": "BR4 FLOOR",
	"11-1QC": "R11-1 QC", "R11-1QC": "R11-1 QC", "11-2 QC": "R11-2 QC", "R11-2 QC": "R11-2 QC",
	"SHIPPING": "SHIPPING DESK",
}
# Places on the Inventory tab that aren't Digit bins. Created under Main Warehouse when lots are loaded.
NEW_BINS = ("R7 WALL", "R7 BAY DOOR", "SHIP WALL", "NEW WAREHOUSE", "BR4 FLOOR", "BR5 FLOOR", "BR6 FLOOR",
	"B1 FLOOR", "B8 FLOOR", "BR BACK", "R11-1 QC", "R11-2 QC")
UNASSIGNED = "UNASSIGNED"


def lot_date(lot):
	"""SD + YY + day of year + letter, e.g. SD26106D = Apr 16 2026. None when the lot doesn't follow it."""
	m = LOT_RE.match((lot or "").upper())
	if not m:
		return None
	year, day = 2000 + int(m.group(1)), int(m.group(2))
	try:
		date = datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)
	except OverflowError:
		return None
	return date if 1 <= day <= 366 and date.year == year else None


def _norm(text):
	t = re.sub(r"\s+", " ", (text or "").upper().strip())
	t = re.sub(r"^(R\d+|B\d+)FLOOR$", r"\1 FLOOR", t)
	return LOCATION_ALIASES.get(t, t)


def resolve_location(text, bins):
	"""Bin for a workbook Location. `bins` maps upper-cased bin names to warehouse names.

	Returns (warehouse_name or UNASSIGNED, exact) where exact is False when the text named more than one place
	or needed a guess, so the caller keeps the original text as a note.
	"""
	t = _norm(text)
	if t in bins:
		return bins[t], True
	first = _norm(t.split("/")[0])
	if first in bins:
		return bins[first], False
	return UNASSIGNED, False

