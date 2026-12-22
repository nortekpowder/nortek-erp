import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import validate_email_address


class NortekShippingSettings(Document):
	def validate(self):
		for addr in recipients(self.shipped_today_recipients):
			if not validate_email_address(addr):
				frappe.throw(_("{0} is not an email address.").format(frappe.bold(addr)))


def recipients(text):
	return [a.strip() for a in (text or "").replace(",", "\n").splitlines() if a.strip()]
