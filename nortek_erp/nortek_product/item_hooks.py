from nortek_erp.nortek_product.code_parser import parse

PARSED_FIELDS = ("chemistry", "gloss_nominal", "gloss_min", "gloss_max", "surface", "color_family", "match_number")


def set_code_fields(doc, method=None):
	"""Item.validate: fill the code attributes from item_code (blank when it doesn't fit)."""
	p = parse(doc.item_code)
	for field in PARSED_FIELDS:
		doc.set(field, getattr(p, field))
	doc.code_parsed = 1 if p.parsed else 0


def default_group(item_code):
	"""Group for a code typed in by hand: a patterned code is a Custom Color (Stock Colors come from the
	stock price list), anything else goes to Other."""
	return "Custom Color" if parse(item_code).parsed else "Other"


def set_default_group(doc, method=None):
	"""Item.before_validate: new codes created from an order line or quick entry often have no group yet."""
	if not doc.item_group or doc.item_group == "All Item Groups":
		doc.item_group = default_group(doc.item_code)
