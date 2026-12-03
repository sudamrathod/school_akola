# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from school_management.fees import accounting
from school_management.fees.doctype.fee_invoice.fee_invoice import update_invoice_status
from school_management.fees.doctype.fee_payment.fee_payment import update_refunded_amount


class FeeRefund(Document):
	def validate(self):
		if flt(self.refund_amount) <= 0:
			frappe.throw(_("Refund Amount must be greater than zero"))
		pay = frappe.get_doc("Fee Payment", self.fee_payment)
		if pay.docstatus != 1:
			frappe.throw(_("Fee Payment {0} is not submitted").format(self.fee_payment))
		if pay.student != self.student:
			frappe.throw(_("Fee Payment {0} belongs to another student").format(self.fee_payment))
		other = self.other_refunds({"fee_payment": self.fee_payment})
		if flt(self.refund_amount) + other - flt(pay.paid_amount) > 0.005:
			frappe.throw(_("Refund exceeds the refundable balance {0} of payment {1}").format(
				flt(pay.paid_amount) - other, self.fee_payment))
		if self.fee_invoice:
			allocated = sum(flt(a.allocated_amount) for a in pay.allocations if a.fee_invoice == self.fee_invoice)
			if not allocated:
				frappe.throw(_("Invoice {0} is not allocated in payment {1}").format(self.fee_invoice, self.fee_payment))
			other_inv = self.other_refunds({"fee_payment": self.fee_payment, "fee_invoice": self.fee_invoice})
			if flt(self.refund_amount) + other_inv - allocated > 0.005:
				frappe.throw(_("Refund exceeds the amount {0} allocated to invoice {1}").format(allocated - other_inv, self.fee_invoice))
		else:
			other_unalloc = self.other_refunds({"fee_payment": self.fee_payment, "fee_invoice": ("is", "not set")})
			if flt(self.refund_amount) + other_unalloc - flt(pay.unallocated_amount) > 0.005:
				frappe.throw(_("Without an invoice only the unallocated amount ({0}) can be refunded").format(
					flt(pay.unallocated_amount) - other_unalloc))

	def other_refunds(self, filters):
		filters.update({"docstatus": 1, "name": ("!=", self.name)})
		return flt(sum(frappe.get_all("Fee Refund", filters=filters, pluck="refund_amount")))

	def on_submit(self):
		self.update_links()
		accounting.post_refund(self)

	def on_cancel(self):
		self.update_links()
		accounting.cancel_je(self)

	def update_links(self):
		update_refunded_amount(self.fee_payment)
		if self.fee_invoice:
			update_invoice_status(self.fee_invoice)
