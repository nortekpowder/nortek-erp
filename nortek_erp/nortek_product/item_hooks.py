from nortek_erp.nortek_product.code_parser import parse

PARSED_FIELDS = ("chemistry", "gloss_nominal", "gloss_min", "gloss_max", "surface", "color_family", "match_number")


def set_code_fields(doc, method=None):
	"""Item.validate: fill the code attributes from item_code (blank when it doesn't fit)."""
	p = parse(doc.item_code)
	for field in PARSED_FIELDS:
		doc.set(field, getattr(p, field))
	doc.code_parsed = 1 if p.parsed else 0
