# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from school_management.fees import accounting
from school_management.fees.doctype.fee_invoice.fee_invoice import update_invoice_status


class FeeWriteOff(Document):
	def validate(self):
		inv = frappe.db.get_value("Fee Invoice", self.fee_invoice, ["docstatus", "outstanding_amount", "student"], as_dict=True)
		if inv.docstatus != 1:
			frappe.throw(_("Invoice must be submitted"))
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be greater than zero"))
		if self.docstatus == 0 and flt(self.amount) - flt(inv.outstanding_amount) > 0.005:
			frappe.throw(_("Write-off cannot exceed the outstanding amount {0}").format(inv.outstanding_amount))
		self.student = inv.student

	def on_submit(self):
		update_invoice_status(self.fee_invoice)
		accounting.post_write_off(self)

	def on_cancel(self):
		update_invoice_status(self.fee_invoice)
		accounting.cancel_je(self)
