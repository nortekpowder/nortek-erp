"""Site-wide defaults for Nortek, applied on install and on every migrate.

Kept in code (not hand-set in the UI) so dev and prod stay identical.
Each step is idempotent and only writes when a value differs.
"""

import frappe

TIME_ZONE = "America/New_York"
DATE_FORMAT = "mm-dd-yyyy"
STOCK_UOM = "lbs"  # Tom (Dec 7): show "lbs", not "Pound"
OTP_ISSUER = "Nortek ERP"
# Users get two-factor when any of their roles has it on (Frappe rule).
TWO_FACTOR_ROLES = ("Desk User", "System Manager")


def apply():
	_system_settings()
	_two_factor()
	_stock_uom()
	_companies()
	frappe.db.commit()


def _set_single(doctype, values):
	# Direct writes: a fresh site (before the setup wizard) fails full validation
	# on System Settings (language is mandatory), and these values need none.
	for field, value in values.items():
		if frappe.db.get_single_value(doctype, field) != value:
			frappe.db.set_single_value(doctype, field, value)
	frappe.clear_cache(doctype=doctype)


def _system_settings():
	_set_single("System Settings", {"time_zone": TIME_ZONE, "date_format": DATE_FORMAT})


def _two_factor():
	# Tom, 2026-12-04: two-factor login for everyone, via an authenticator app.
	_set_single(
		"System Settings",
		{"enable_two_factor_auth": 1, "two_factor_method": "OTP App", "otp_issuer_name": OTP_ISSUER},
	)
	for role in TWO_FACTOR_ROLES:
		if frappe.db.exists("Role", role) and not frappe.db.get_value("Role", role, "two_factor_auth"):
			frappe.db.set_value("Role", role, "two_factor_auth", 1)


def _stock_uom():
	if not frappe.db.exists("UOM", STOCK_UOM):
		if frappe.db.exists("UOM", "Pound"):
			# Rename rather than add, so items and conversions already on "Pound" follow along.
			frappe.rename_doc("UOM", "Pound", STOCK_UOM, force=True, show_alert=False)
			frappe.db.set_value("UOM", STOCK_UOM, "uom_name", STOCK_UOM)
		else:
			frappe.get_doc({"doctype": "UOM", "uom_name": STOCK_UOM, "must_be_whole_number": 0}).insert(
				ignore_permissions=True
			)
	# Lots (SD26106D...) are ERPNext Batches, which need batch tracking switched on.
	# Tom (Dec 10): suggest the oldest lot with stock first. Lots are dated by their lot number on load.
	_set_single("Stock Settings", {"stock_uom": STOCK_UOM, "enable_serial_and_batch_no_for_item": 1,
		"pick_serial_and_batch_based_on": "FIFO"})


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
