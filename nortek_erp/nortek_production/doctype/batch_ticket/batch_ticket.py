"""Batch Ticket (Tom, Dec 15): one batch of one product code through Mixing, QC, Extruding and Grinding.

Not an ERPNext Work Order: those need a BOM, and Nortek formulas never go in the ERP. A ticket records each
step's start and stop, who worked it, and the weight going in and coming out. Lot numbers come from Nortek's
lot program and are typed in by hand. Completing the ticket puts the finished lb into stock as that lot, at $0
(QuickBooks does the accounting).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, date_diff, flt, getdate, now_datetime, time_diff_in_hours, today

STEPS = ("Mixing", "QC", "Extruding", "Grinding")


class BatchTicket(Document):
	def validate(self):
		self._guard_status()
		if self.lot_no:
			self.lot_no = self.lot_no.strip().upper()
			self._check_lot()
		for row in self.steps:
			row.hours = flt(time_diff_in_hours(row.stopped_at, row.started_at), 2) if row.started_at and row.stopped_at else 0
		mixing = next((r for r in self.steps if r.step == "Mixing" and r.started_at), None)
		self.mixing_date = getdate(mixing.started_at) if mixing else None
		self.days_since_mixing = days_since(self.mixing_date, self.completed_at)

	def on_trash(self):
		# The order line can be sent to production again.
		for row in self.orders:
			if row.so_detail:
				frappe.db.set_value("Sales Order Item", row.so_detail, "nortek_batch_ticket", None)

	def _guard_status(self):
		# Status only moves through Start Step / Complete, so a drag on the board can't skip a step or put
		# a lot into stock without a receipt.
		if self.is_new() or self.flags.moving_step:
			return
		before = self.get_doc_before_save()
		if before and before.status != self.status:
			frappe.throw(_("Open the batch ticket and use Start Step, Stop Step or Complete to move it."))

	def _check_lot(self):
		other = frappe.db.get_value("Batch Ticket", {"lot_no": self.lot_no, "name": ("!=", self.name)}, "name")
		if other:
			frappe.throw(_("Lot {0} is already on batch ticket {1}.").format(self.lot_no, other))
		item = frappe.db.get_value("Batch", self.lot_no, "item")
		if item and item != self.item_code:
			frappe.throw(_("Lot {0} already belongs to {1}.").format(self.lot_no, item))

	def open_step(self):
		return next((r for r in reversed(self.steps) if r.started_at and not r.stopped_at), None)

	def next_step(self):
		if self.status == "Complete":
			return None
		done = self.status if self.status in STEPS else None
		return STEPS[STEPS.index(done) + 1] if done and done != STEPS[-1] else (None if done else STEPS[0])

	@frappe.whitelist()
	def start_step(self, crew=None, start_weight=None):
		if self.open_step():
			frappe.throw(_("Stop {0} before starting the next step.").format(self.open_step().step))
		step = self.next_step()
		if not step:
			frappe.throw(_("All steps are done. Complete the batch."))
		last = self.steps[-1] if self.steps else None
		self.append("steps", {
			"step": step, "started_at": now_datetime(), "crew": crew or (last.crew if last else None),
			"start_weight": flt(start_weight) if start_weight not in (None, "") else (
				last.finish_weight if last else self.planned_qty),
		})
		self.status = step
		self.flags.moving_step = True
		self.save()
		return step

	@frappe.whitelist()
	def stop_step(self, finish_weight=None, crew=None, notes=None, qc_result=None):
		row = self.open_step()
		if not row:
			frappe.throw(_("No step is running."))
		row.stopped_at = now_datetime()
		if finish_weight not in (None, ""):
			row.finish_weight = flt(finish_weight)
		if crew:
			row.crew = crew
		if notes:
			row.notes = notes
		if row.step == "QC" and qc_result:
			self.qc_result = qc_result
		self.save()
		return row.step

	@frappe.whitelist()
	def complete(self, lot_no=None, warehouse=None, box_size=None):
		if box_size not in (None, ""):
			self.box_size = flt(box_size)
		if lot_no:
			self.lot_no = lot_no
		if warehouse:
			self.warehouse = warehouse
		grinding = next((r for r in reversed(self.steps) if r.step == "Grinding"), None)
		if self.status != "Grinding" or not grinding or not grinding.stopped_at:
			frappe.throw(_("Finish the Grinding step before completing the batch."))
		if not flt(grinding.finish_weight):
			frappe.throw(_("Enter the Grinding finish weight first."))
		if not self.lot_no:
			frappe.throw(_("Type in the lot number first."))
		if not self.warehouse:
			frappe.throw(_("Pick the shelf location the lot goes to."))
		if not cint(frappe.db.get_value("Item", self.item_code, "has_batch_no")):
			frappe.throw(_("{0} isn't set up for lots (Has Batch No is off on the product).").format(self.item_code))
		self.validate()  # uppercases and checks the lot before anything is posted
		self.finished_qty = flt(grinding.finish_weight)
		self.stock_entry = receive_lot(self)
		set_boxes(self)
		self.status = "Complete"
		self.completed_at = now_datetime()
		self.flags.moving_step = True
		self.save()
		return self.stock_entry


def days_since(mixing_date, completed_at=None):
	if not mixing_date:
		return None
	end = getdate(completed_at) if completed_at else getdate(today())
	return max(date_diff(end, mixing_date), 0)


def receive_lot(ticket):
	"""The finished lb go into stock as the ticket's lot, at $0."""
	if not frappe.db.exists("Batch", ticket.lot_no):
		frappe.get_doc({"doctype": "Batch", "batch_id": ticket.lot_no, "item": ticket.item_code,
			"manufacturing_date": ticket.mixing_date or today(),
			"nortek_lot_note": f"Batch ticket {ticket.name}"}).insert(ignore_permissions=True)
	company = frappe.db.get_value("Warehouse", ticket.warehouse, "company")
	se = frappe.get_doc({
		"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt",
		"company": company, "remarks": f"Finished batch {ticket.name}",
		"items": [{"item_code": ticket.item_code, "t_warehouse": ticket.warehouse, "qty": ticket.finished_qty,
			"uom": frappe.db.get_value("Item", ticket.item_code, "stock_uom"), "conversion_factor": 1,
			"basic_rate": 0, "allow_zero_valuation_rate": 1, "set_basic_rate_manually": 1,
			"use_serial_batch_fields": 1, "batch_no": ticket.lot_no}],
	})
	se.insert(ignore_permissions=True)
	se.submit()
	return se.name


def set_boxes(ticket):
	from nortek_erp.nortek_stock.boxes import split

	box = flt(ticket.box_size) or 50
	qty = flt(frappe.db.get_value("Batch", ticket.lot_no, "batch_qty")) or ticket.finished_qty
	full, partial = split(qty, box)
	frappe.db.set_value("Batch", ticket.lot_no, {"nortek_box_size": box, "nortek_full_boxes": full,
		"nortek_partial_lb": partial}, update_modified=False)


def refresh_days_since_mixing():
	"""Daily: keep Days Since Mixing current on batches still in production."""
	for name, mixed in frappe.get_all("Batch Ticket", {"status": ("not in", ("Planned", "Complete")),
			"mixing_date": ("is", "set")}, ["name", "mixing_date"], as_list=True):
		frappe.db.set_value("Batch Ticket", name, "days_since_mixing", days_since(mixed), update_modified=False)
