# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from school_management.fees import accounting
from school_management.fees.doctype.fee_invoice.fee_invoice import update_invoice_status


class FeePayment(Document):
	def validate(self):
		if flt(self.paid_amount) <= 0:
			frappe.throw(_("Paid Amount must be greater than zero"))
		mode_type = frappe.db.get_value("Mode of Payment", self.mode_of_payment, "type")
		if mode_type and mode_type != "Cash" and not self.reference_no:
			frappe.throw(_("Reference No is mandatory for {0} payments").format(self.mode_of_payment))
		self.validate_allocations()

	def validate_allocations(self):
		seen = set()
		total = 0
		for row in self.allocations:
			if row.fee_invoice in seen:
				frappe.throw(_("Row {0}: Invoice {1} is repeated").format(row.idx, row.fee_invoice))
			seen.add(row.fee_invoice)
			inv = frappe.db.get_value(
				"Fee Invoice", row.fee_invoice, ["student", "docstatus", "outstanding_amount", "due_date"], as_dict=True
			)
			if inv.student != self.student:
				frappe.throw(_("Row {0}: Invoice {1} belongs to another student").format(row.idx, row.fee_invoice))
			if inv.docstatus != 1:
				frappe.throw(_("Row {0}: Invoice {1} is not submitted").format(row.idx, row.fee_invoice))
			if flt(row.allocated_amount) <= 0:
				frappe.throw(_("Row {0}: Allocated Amount must be greater than zero").format(row.idx))
			row.due_date = inv.due_date
			if self.docstatus == 0:
				row.invoice_outstanding = inv.outstanding_amount
			if flt(row.allocated_amount) - flt(inv.outstanding_amount) > 0.005 and self.docstatus == 0:
				frappe.throw(
					_("Row {0}: Allocated {1} exceeds outstanding {2} of invoice {3}").format(
						row.idx, frappe.format(row.allocated_amount, "Currency"),
						frappe.format(inv.outstanding_amount, "Currency"), row.fee_invoice,
					)
				)
			total += flt(row.allocated_amount)
		if total - flt(self.paid_amount) > 0.005:
			frappe.throw(_("Total allocated ({0}) cannot exceed the paid amount ({1})").format(total, self.paid_amount))
		self.total_allocated = total
		self.unallocated_amount = flt(self.paid_amount) - total

	def before_submit(self):
		# re-check against latest outstanding (another receipt may have been submitted meanwhile)
		for row in self.allocations:
			outstanding = frappe.db.get_value("Fee Invoice", row.fee_invoice, "outstanding_amount", for_update=True)
			if flt(row.allocated_amount) - flt(outstanding) > 0.005:
				frappe.throw(_("Row {0}: Invoice {1} outstanding is now {2}").format(row.idx, row.fee_invoice, outstanding))

	@frappe.whitelist()
	def get_outstanding_invoices(self):
		"""Allocate the paid amount to the oldest outstanding invoices first."""
		self.set("allocations", [])
		invoices = frappe.get_all(
			"Fee Invoice",
			filters={"student": self.student, "docstatus": 1, "outstanding_amount": (">", 0)},
			fields=["name", "due_date", "outstanding_amount"],
			order_by="due_date asc, posting_date asc",
		)
		remaining = flt(self.paid_amount) or sum(flt(i.outstanding_amount) for i in invoices)
		if not flt(self.paid_amount):
			self.paid_amount = remaining
		for inv in invoices:
			if remaining <= 0:
				break
			amount = min(remaining, flt(inv.outstanding_amount))
			self.append("allocations", {"fee_invoice": inv.name, "due_date": inv.due_date,
				"invoice_outstanding": inv.outstanding_amount, "allocated_amount": amount})
			remaining -= amount
		self.validate_allocations()
		return self.allocations

	def on_submit(self):
		self.update_invoices()
		accounting.post_payment(self)
		frappe.enqueue(send_receipt_notification, payment=self.name, enqueue_after_commit=True, queue="short")

	def on_cancel(self):
		self.update_invoices()
		accounting.cancel_je(self)

	def update_invoices(self):
		for row in self.allocations:
			update_invoice_status(row.fee_invoice)


def send_receipt_notification(payment):
	from school_management.utils import notify_guardians

	doc = frappe.get_doc("Fee Payment", payment)
	notify_guardians(
		doc.student,
		_("Fee receipt {0}").format(doc.name),
		_("Dear Parent,<br><br>We have received <b>{0}</b> for {1} on {2} ({3}{4}). Receipt No. <b>{5}</b>. Thank you.").format(
			frappe.format(doc.paid_amount, "Currency"), doc.student_name, frappe.format(doc.posting_date, "Date"),
			doc.mode_of_payment, f", Ref {doc.reference_no}" if doc.reference_no else "", doc.name),
		"Fee Payment", doc.name)


def update_refunded_amount(payment):
	refunded = frappe.db.sql(
		"select ifnull(sum(refund_amount), 0) from `tabFee Refund` where docstatus = 1 and fee_payment = %s", payment
	)[0][0]
	frappe.db.set_value("Fee Payment", payment, "refunded_amount", refunded, update_modified=False)


def record_gateway_payment(student, amount, mode_of_payment, transaction_id, invoices=None):
	"""Idempotent entry point for payment-gateway callbacks.

	`transaction_id` acts as the idempotency key: repeated callbacks return the same receipt."""
	existing = frappe.db.get_value("Fee Payment", {"gateway_transaction_id": transaction_id, "docstatus": ("<", 2)})
	if existing:
		return existing
	pay = frappe.get_doc({
		"doctype": "Fee Payment",
		"student": student,
		"mode_of_payment": mode_of_payment,
		"paid_amount": amount,
		"reference_no": transaction_id,
		"gateway_transaction_id": transaction_id,
	})
	if invoices:
		for inv, amt in invoices:
			pay.append("allocations", {"fee_invoice": inv, "allocated_amount": amt})
	else:
		pay.get_outstanding_invoices()
	pay.flags.ignore_permissions = True
	pay.insert()
	pay.submit()
	return pay.name
