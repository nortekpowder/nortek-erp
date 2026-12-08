"""Returns and exchanges claim log (Tom, Dec 8: "create a tab"), replacing the workbook's Returns tab.

Same rules as the workbook: a claim closes when Date Closed is entered, and Days Open counts until then.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import date_diff, getdate, today


class ReturnClaim(Document):
	def validate(self):
		self.status = "Closed" if self.date_closed else "Open"
		end = self.date_closed or today()
		self.days_open = max(date_diff(end, self.date_opened), 0) if self.date_opened else 0
		if self.lot_no:
			self.lot_no = self.lot_no.strip().upper()


def refresh_days_open():
	"""Daily: Days Open keeps counting on open claims."""
	for name, opened in frappe.get_all("Return Claim", {"status": "Open"}, ["name", "date_opened"], as_list=True):
		if opened:
			frappe.db.set_value("Return Claim", name, "days_open", max((getdate(today()) - getdate(opened)).days, 0),
				update_modified=False)
