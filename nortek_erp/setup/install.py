import frappe

from nortek_erp.setup import custom_fields, defaults, master_setup


def after_migrate():
	custom_fields.apply()
	defaults.apply()
	master_setup.apply()
	frappe.db.commit()
