import frappe

from nortek_erp.setup import custom_fields, defaults, list_views, master_setup, production, selling, shipping, workspace


def after_migrate():
	custom_fields.apply()
	defaults.apply()
	master_setup.apply()
	list_views.apply()
	selling.apply()
	production.apply()
	shipping.apply()
	workspace.apply()
	frappe.db.commit()
