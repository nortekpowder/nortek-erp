"""Site-wide defaults for Nortek, applied on install and on every migrate.

Kept in code (not hand-set in the UI) so dev and prod stay identical.
Each step is idempotent and only writes when a value differs.
"""

import frappe

TIME_ZONE = "America/New_York"
DATE_FORMAT = "mm-dd-yyyy"
STOCK_UOM = "Pound"


def apply():
	_system_settings()
	_stock_uom()
	_companies()
	frappe.db.commit()


def _set_single(doctype, values):
	doc = frappe.get_single(doctype)
	changed = False
	for field, value in values.items():
		if doc.get(field) != value:
			doc.set(field, value)
			changed = True
	if changed:
		doc.flags.ignore_permissions = True
		doc.save()


def _system_settings():
	_set_single("System Settings", {"time_zone": TIME_ZONE, "date_format": DATE_FORMAT})


def _stock_uom():
	if not frappe.db.exists("UOM", STOCK_UOM):
		frappe.get_doc({"doctype": "UOM", "uom_name": STOCK_UOM, "must_be_whole_number": 0}).insert(
			ignore_permissions=True
		)
	_set_single("Stock Settings", {"stock_uom": STOCK_UOM})


def _companies():
	# Accounting lives in QuickBooks: stock moves must not post ledger entries.
	for name in frappe.get_all("Company", pluck="name"):
		if frappe.db.get_value("Company", name, "enable_perpetual_inventory"):
			if frappe.db.exists("Stock Ledger Entry", {"company": name}):
				frappe.log_error(
					title="Nortek defaults",
					message=f"Perpetual inventory left on for {name}: stock entries already exist.",
				)
				continue
			frappe.db.set_value("Company", name, "enable_perpetual_inventory", 0)
