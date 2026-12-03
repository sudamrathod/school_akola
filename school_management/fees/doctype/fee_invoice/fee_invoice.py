# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate

from school_management.fees import accounting


class FeeInvoice(Document):
	def validate(self):
		self.validate_enrollment()
		if getdate(self.due_date) < getdate(self.posting_date) and not cint(self.allow_due_before_posting):
			frappe.throw(_("Due Date cannot be before Posting Date unless approved"))
		self.calculate_totals()
		if self.docstatus == 0:
			self.status = "Draft"
			self.paid_amount = self.write_off_amount = 0
			self.outstanding_amount = self.grand_total

	def validate_enrollment(self):
		enr = frappe.db.get_value(
			"Student Enrollment", self.enrollment, ["student", "status", "academic_year", "school_class"], as_dict=True
		)
		if enr.student != self.student:
			frappe.throw(_("Enrollment {0} does not belong to student {1}").format(self.enrollment, self.student))
		if enr.status not in ("Active", "Promoted") and not self.late_fee_for:
			frappe.throw(_("Enrollment {0} is {1}; invoices can only be raised on active enrollments").format(self.enrollment, enr.status))
		self.academic_year = enr.academic_year
		self.school_class = enr.school_class

	def calculate_totals(self):
		if not self.items:
			frappe.throw(_("Add at least one charge line"))
		total = discount = 0
		for item in self.items:
			if flt(item.amount) <= 0:
				frappe.throw(_("Row {0}: Amount must be greater than zero").format(item.idx))
			if flt(item.discount) < 0 or flt(item.discount) > flt(item.amount):
				frappe.throw(_("Row {0}: Discount must be between 0 and the amount").format(item.idx))
			item.net_amount = flt(item.amount) - flt(item.discount)
			total += flt(item.amount)
			discount += flt(item.discount)
		self.total_amount = total
		self.discount_amount = discount
		self.grand_total = total - discount

	def on_submit(self):
		self.update_status()
		accounting.post_invoice(self)

	def on_cancel(self):
		if flt(self.paid_amount) > 0:
			frappe.throw(_("Cancel the linked fee payments before cancelling this invoice"))
		accounting.cancel_je(self)
		self.db_set("status", "Cancelled")

	def update_status(self):
		update_invoice_status(self.name, doc=self)


def update_invoice_status(invoice, doc=None):
	"""Recalculate paid / outstanding from submitted transactions (never edited manually)."""
	doc = doc or frappe.get_doc("Fee Invoice", invoice)
	if doc.docstatus == 2:
		return
	allocated = frappe.db.sql(
		"""select ifnull(sum(pa.allocated_amount), 0) from `tabPayment Allocation` pa
		join `tabFee Payment` fp on fp.name = pa.parent where fp.docstatus = 1 and pa.fee_invoice = %s""",
		doc.name,
	)[0][0]
	refunded = frappe.db.sql(
		"select ifnull(sum(refund_amount), 0) from `tabFee Refund` where docstatus = 1 and fee_invoice = %s", doc.name
	)[0][0]
	written_off = frappe.db.sql(
		"select ifnull(sum(amount), 0) from `tabFee Write Off` where docstatus = 1 and fee_invoice = %s", doc.name
	)[0][0]
	paid = flt(allocated) - flt(refunded)
	outstanding = flt(doc.grand_total) - paid - flt(written_off)
	if doc.docstatus == 0:
		status = "Draft"
	elif outstanding <= 0.005:
		status = "Paid"
	elif getdate(doc.due_date) < getdate(nowdate()):
		status = "Overdue"
	elif paid > 0:
		status = "Partly Paid"
	else:
		status = "Unpaid"
	doc.db_set({"paid_amount": paid, "write_off_amount": written_off, "outstanding_amount": outstanding, "status": status})
	return outstanding


def get_concession_discounts(student, academic_year, items):
	"""Return {row_index: discount} for submitted Fee Concessions."""
	concessions = frappe.get_all(
		"Fee Concession",
		filters={"student": student, "academic_year": academic_year, "docstatus": 1},
		fields=["fee_category", "discount_type", "value"],
	)
	discounts = {i: 0.0 for i in range(len(items))}
	for c in concessions:
		remaining_amount = flt(c.value)
		for i, item in enumerate(items):
			if c.fee_category and c.fee_category != item["fee_category"]:
				continue
			available = flt(item["amount"]) - discounts[i]
			if c.discount_type == "Percentage":
				d = flt(item["amount"]) * flt(c.value) / 100
			else:
				d = remaining_amount
			d = min(d, available)
			discounts[i] += d
			if c.discount_type == "Amount":
				remaining_amount -= d
				if remaining_amount <= 0:
					break
	return discounts


def make_invoice(enrollment, fee_structure, instalment=None, posting_date=None, due_date=None, fee_schedule=None):
	"""Build (unsaved) Fee Invoice for an enrollment from a fee structure / instalment."""
	enr = frappe.get_doc("Student Enrollment", enrollment)
	fs = frappe.get_doc("Fee Structure", fee_structure)
	factor = 1.0
	if instalment:
		row = fs.get_instalment(instalment)
		if not row:
			frappe.throw(_("Instalment {0} not found in {1}").format(instalment, fee_structure))
		factor = flt(row.percentage) / 100
		due_date = due_date or row.due_date
	items = [
		{"fee_category": i.fee_category, "description": i.description or instalment, "amount": flt(i.amount * factor, 2)}
		for i in fs.items
	]
	discounts = get_concession_discounts(enr.student, enr.academic_year, items)
	for idx, item in enumerate(items):
		item["discount"] = flt(discounts[idx], 2)
	posting_date = posting_date or nowdate()
	inv = frappe.get_doc({
		"doctype": "Fee Invoice",
		"student": enr.student,
		"enrollment": enr.name,
		"posting_date": posting_date,
		"due_date": due_date or posting_date,
		"fee_structure": fee_structure,
		"instalment": instalment,
		"fee_schedule": fee_schedule,
		"items": items,
	})
	return inv


@frappe.whitelist()
def create_invoice_for_enrollment(enrollment, fee_structure=None, instalment=None, due_date=None):
	frappe.has_permission("Fee Invoice", "create", throw=True)
	fee_structure = fee_structure or frappe.db.get_value("Student Enrollment", enrollment, "fee_structure")
	if not fee_structure:
		frappe.throw(_("No Fee Structure set on enrollment {0}").format(enrollment))
	inv = make_invoice(enrollment, fee_structure, instalment or None, due_date=due_date)
	inv.insert()
	return inv.name
