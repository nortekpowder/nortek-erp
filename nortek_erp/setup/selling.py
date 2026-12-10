"""Sales Order setup Tom confirmed for Phase 2 (Dec 8), kept in code so dev and prod match."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

# New orders continue the workbook's numbering: SO2931, SO2932, ... (no zero padding).
SO_SERIES = "SO.#"
SO_PREFIX = "SO"
SO_LAST_WORKBOOK_NUMBER = 2930  # the workbook's "Next SO #" was SO2931 on Dec 8

# Stock Price tab (Tom, Dec 8): the 50 lb per-lb price is the list price; smaller orders pay an adder.
# Same rules as the workbook's settings: 44 lb or more gets the 50 lb price, 25 lb or more the 25 lb price
# (+$1.50/lb), anything less the 5 lb price (+$11/lb). Created once as Pricing Rules on Stock Color items;
# after that they're edited in the UI (Selling > Pricing Rule) and never overwritten here.
PRICE_LIST = "Standard Selling"
CURRENCY = "USD"
STOCK_GROUP = "Stock Color"
PRICE_TIERS = [
	# title, min lb, max lb, adder $/lb
	("Stock price: 25 lb tier", 25, 43.999, 1.5),
	("Stock price: 5 lb tier", 0, 24.999, 11),
]

# No sales tax on orders or delivery notes (Tom, Dec 10: "Remove everything tax related"; customers are
# resale exempt and any tax is handled in QuickBooks). The tax fields are hidden and every sales tax
# template is turned off, so ERPNext's default "US ST 6%" can't be added to an order.
TAX_DOCTYPES = ("Sales Order", "Delivery Note")
TAX_FIELDS = ("tax_id", "tax_category", "taxes_and_charges", "exempt_from_sales_tax", "taxes",
	"base_total_taxes_and_charges", "total_taxes_and_charges", "other_charges_calculation",
	"taxes_section", "sec_tax_breakup")
TAX_ITEM_FIELDS = ("item_tax_template", "item_tax_rate")


def apply():
	make_property_setter("Sales Order", "naming_series", "options", SO_SERIES, "Text")
	make_property_setter("Sales Order", "naming_series", "default", SO_SERIES, "Text")
	_bump_series(SO_PREFIX, SO_LAST_WORKBOOK_NUMBER)
	# The requested ship date is typed on each line (Tom, Dec 8).
	make_property_setter("Sales Order Item", "delivery_date", "label", "Requested Ship Date", "Data")
	make_property_setter("Sales Order", "delivery_date", "label", "Requested Ship Date", "Data")
	_price_list()
	_price_tiers()
	_no_sales_tax()


def _no_sales_tax():
	for dt in TAX_DOCTYPES:
		for child, fields in ((dt, TAX_FIELDS), (dt + " Item", TAX_ITEM_FIELDS)):
			meta = frappe.get_meta(child)
			for f in fields:
				if meta.has_field(f):
					make_property_setter(child, f, "hidden", 1, "Check")
	for name in frappe.get_all("Sales Taxes and Charges Template",
			filters={"disabled": 0}, or_filters={"is_default": 1}, pluck="name"):
		frappe.db.set_value("Sales Taxes and Charges Template", name, {"disabled": 1, "is_default": 0})


def _price_list():
	if not frappe.db.exists("Price List", PRICE_LIST):
		frappe.get_doc({"doctype": "Price List", "price_list_name": PRICE_LIST, "selling": 1, "buying": 0,
			"currency": CURRENCY, "enabled": 1}).insert(ignore_permissions=True)
	if frappe.db.get_single_value("Selling Settings", "selling_price_list") != PRICE_LIST:
		frappe.db.set_single_value("Selling Settings", "selling_price_list", PRICE_LIST)


def _price_tiers():
	if not frappe.db.exists("Item Group", STOCK_GROUP):
		return
	for title, min_qty, max_qty, adder in PRICE_TIERS:
		if frappe.db.exists("Pricing Rule", {"title": title}):
			continue
		frappe.get_doc({
			"doctype": "Pricing Rule", "title": title, "apply_on": "Item Group",
			"item_groups": [{"item_group": STOCK_GROUP}], "price_or_product_discount": "Price",
			"selling": 1, "buying": 0, "applicable_for": "", "currency": CURRENCY,
			"min_qty": min_qty, "max_qty": max_qty, "rate_or_discount": "Discount Percentage",
			"discount_percentage": 0, "margin_type": "Amount", "margin_rate_or_amount": adder,
			"for_price_list": PRICE_LIST,
		}).insert(ignore_permissions=True)


def _bump_series(prefix, at_least):
	"""Never moves the counter backwards, so re-running migrate is safe once real orders exist."""
	current = frappe.db.sql("select current from `tabSeries` where name=%s", prefix)
	if not current:
		frappe.db.sql("insert into `tabSeries` (name, current) values (%s, %s)", (prefix, at_least))
	elif current[0][0] < at_least:
		frappe.db.sql("update `tabSeries` set current=%s where name=%s", (at_least, prefix))
