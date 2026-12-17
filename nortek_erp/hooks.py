app_name = "nortek_erp"
app_title = "Nortek ERP"
app_publisher = "Nortek Powder Coating LLC"
app_description = "Nortek Order Desk: thin customizations on ERPNext"
app_email = "info@nortekpowder.com"
app_license = "proprietary"
required_apps = ["erpnext"]

# Customizations ship as fixtures so they live in git, never as hand edits on prod.
# Filled in phase by phase; each entry is filtered to Nortek-owned records only.
fixtures = [
    {"dt": "Role", "filters": [["name", "like", "Nortek%"]]},
    {"dt": "Custom Field", "filters": [["module", "like", "Nortek%"]]},
    {"dt": "Property Setter", "filters": [["module", "like", "Nortek%"]]},
]

after_install = "nortek_erp.setup.install.after_migrate"
after_migrate = "nortek_erp.setup.install.after_migrate"

BOXES = "nortek_erp.nortek_stock.boxes.track_boxes"

doc_events = {
	"Item": {
		"before_validate": "nortek_erp.nortek_product.item_hooks.set_default_group",
		"validate": "nortek_erp.nortek_product.item_hooks.set_code_fields",
	},
	"Sales Order": {"validate": "nortek_erp.nortek_selling.sales_order.warn_past_due"},
	"Delivery Note": {
		"before_submit": "nortek_erp.nortek_selling.sales_order.block_past_due_shipment",
		"on_submit": [BOXES, "nortek_erp.nortek_stock.stock_hooks.flag_empty_lots"],
		"on_cancel": [BOXES, "nortek_erp.nortek_stock.stock_hooks.flag_empty_lots"],
	},
	"Stock Entry": {
		"on_submit": [BOXES, "nortek_erp.nortek_stock.stock_hooks.flag_empty_lots"],
		"on_cancel": [BOXES, "nortek_erp.nortek_stock.stock_hooks.flag_empty_lots"],
	},
	"Stock Reconciliation": {
		"on_submit": "nortek_erp.nortek_stock.stock_hooks.flag_empty_lots",
		"on_cancel": "nortek_erp.nortek_stock.stock_hooks.flag_empty_lots",
	},
}

doctype_js = {
	"Sales Order": "public/js/sales_order.js",
	"Customer": "public/js/order_history_button.js",
	"Item": "public/js/order_history_button.js",
}

# scheduler_events and overrides are added in later phases.

scheduler_events = {
	"daily": [
		"nortek_erp.nortek_selling.doctype.return_claim.return_claim.refresh_days_open",
		"nortek_erp.nortek_production.doctype.batch_ticket.batch_ticket.refresh_days_since_mixing",
	],
	"hourly": ["nortek_erp.nortek_stock.stock_hooks.flag_empty_lots"],
}
