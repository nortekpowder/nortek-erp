"""Sales Order setup Tom confirmed for Phase 2 (Dec 8), kept in code so dev and prod match."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

# New orders continue the workbook's numbering: SO2931, SO2932, ... (no zero padding).
SO_SERIES = "SO.#"
SO_PREFIX = "SO"
SO_LAST_WORKBOOK_NUMBER = 2930  # the workbook's "Next SO #" was SO2931 on Dec 8


def apply():
	make_property_setter("Sales Order", "naming_series", "options", SO_SERIES, "Text")
	make_property_setter("Sales Order", "naming_series", "default", SO_SERIES, "Text")
	_bump_series(SO_PREFIX, SO_LAST_WORKBOOK_NUMBER)
	# The requested ship date is typed on each line (Tom, Dec 8).
	make_property_setter("Sales Order Item", "delivery_date", "label", "Requested Ship Date", "Data")
	make_property_setter("Sales Order", "delivery_date", "label", "Requested Ship Date", "Data")


def _bump_series(prefix, at_least):
	"""Never moves the counter backwards, so re-running migrate is safe once real orders exist."""
	current = frappe.db.sql("select current from `tabSeries` where name=%s", prefix)
	if not current:
		frappe.db.sql("insert into `tabSeries` (name, current) values (%s, %s)", (prefix, at_least))
	elif current[0][0] < at_least:
		frappe.db.sql("update `tabSeries` set current=%s where name=%s", (at_least, prefix))
