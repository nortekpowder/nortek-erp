"""Shipped Today email (Tom, Dec 22): each weekday at 4 PM (site time, New York), the day's shipments go to the
addresses in Nortek Shipping Settings. Needs the outgoing mail account to be set up to actually send."""

import frappe
from frappe.utils import escape_html, fmt_money, formatdate, nowdate

from nortek_erp.nortek_shipping.doctype.nortek_shipping_settings.nortek_shipping_settings import recipients
from nortek_erp.nortek_shipping.report.shipped_today.shipped_today import get_rows, summary

COLUMNS = [("ship_via", "Ship Method"), ("bol_no", "BOL #"), ("customer", "Customer"), ("item_code", "Code"),
	("lot", "Lot"), ("qty", "Lbs"), ("tracking_no", "Tracking #"), ("freight_cost", "Freight Cost")]


def subject(day, s):
	if not s["shipments"]:
		return f"Shipped Today {formatdate(day)}: nothing shipped"
	plural = "" if s["shipments"] == 1 else "s"
	return f"Shipped Today {formatdate(day)}: {s['shipments']} shipment{plural}, {s['lbs']:,.1f} lb"


def body(day, rows, s):
	cell = 'style="border:1px solid #ccc;padding:3px 6px"'
	head = "".join(f"<th {cell}>{label}</th>" for _, label in COLUMNS)
	lines = []
	for r in rows:
		vals = []
		for f, _ in COLUMNS:
			v = r.get(f)
			if f == "qty":
				v = f"{v or 0:,.1f}"
			elif f == "freight_cost":
				v = fmt_money(v, 2, "USD") if v else ""
			vals.append(f"<td {cell}>{escape_html(str(v or ''))}</td>")
		lines.append("<tr>" + "".join(vals) + "</tr>")
	url = frappe.utils.get_url(f"/app/query-report/Shipped Today?from_date={day}&to_date={day}")
	return (f"<p><b>{s['shipments']}</b> shipments, <b>{s['lbs']:,.1f} lb</b>, line total "
		f"<b>{fmt_money(s['amount'], 2, 'USD')}</b>, freight cost {fmt_money(s['freight'], 2, 'USD')}."
		+ (f" {s['no_tracking']} without a tracking #." if s["no_tracking"] else "") + "</p>"
		+ (f'<table style="border-collapse:collapse;font-size:12px"><tr>{head}</tr>{"".join(lines)}</table>'
			if rows else "<p>Nothing shipped today.</p>")
		+ f'<p><a href="{url}">Open Shipped Today in the ERP</a></p>')


def send_shipped_today(day=None):
	settings = frappe.get_cached_doc("Nortek Shipping Settings")
	to = recipients(settings.shipped_today_recipients)
	if not settings.send_shipped_today or not to:
		return None
	day = day or nowdate()
	rows = get_rows(day, day)
	s = summary(rows)
	if not rows and not settings.send_when_nothing_shipped:
		return None
	frappe.sendmail(recipients=to, subject=subject(day, s), message=body(day, rows, s),
		reference_doctype="Nortek Shipping Settings", reference_name="Nortek Shipping Settings")
	return s
