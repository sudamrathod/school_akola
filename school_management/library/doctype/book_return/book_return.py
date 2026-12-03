# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, date_diff, flt, getdate

from school_management.library.doctype.book_copy.book_copy import set_copy_status
from school_management.utils import get_active_enrollment, get_settings


class BookReturn(Document):
	def validate(self):
		issue = frappe.db.get_value("Book Issue", self.book_issue,
			["docstatus", "status", "issue_date", "due_date", "book_copy"], as_dict=True)
		if issue.docstatus != 1:
			frappe.throw(_("Book Issue must be submitted"))
		if self.docstatus == 0 and issue.status != "Issued":
			frappe.throw(_("Book Issue {0} is already {1}").format(self.book_issue, issue.status))
		if getdate(self.return_date) < getdate(issue.issue_date):
			frappe.throw(_("Return Date cannot be before Issue Date"))
		dup = frappe.db.exists("Book Return", {"book_issue": self.book_issue, "docstatus": ("<", 2), "name": ("!=", self.name)})
		if dup:
			frappe.throw(_("A return is already recorded: {0}").format(dup))
		self.days_overdue = max(0, date_diff(self.return_date, issue.due_date))
		calculated = self.days_overdue * flt(get_settings().library_fine_per_day)
		if self.condition == "Lost":
			calculated += flt(frappe.db.get_value("Book Copy", issue.book_copy, "price"))
		if self.docstatus == 0:
			self.fine_amount = calculated
		if cint(self.fine_waived):
			self.fine_amount = 0

	def on_submit(self):
		issue = frappe.get_doc("Book Issue", self.book_issue)
		status = "Lost" if self.condition == "Lost" else "Returned"
		issue.db_set({"status": status, "return_date": self.return_date})
		set_copy_status(issue.book_copy, {"Good": "Available", "Damaged": "Damaged", "Lost": "Lost"}[self.condition])
		self.make_fine_invoice(issue)

	def on_cancel(self):
		issue = frappe.get_doc("Book Issue", self.book_issue)
		if self.fee_invoice and frappe.db.get_value("Fee Invoice", self.fee_invoice, "docstatus") == 1:
			frappe.throw(_("Cancel fine invoice {0} first").format(self.fee_invoice))
		issue.db_set({"status": "Issued", "return_date": None})
		set_copy_status(issue.book_copy, "Issued")

	def make_fine_invoice(self, issue):
		category = get_settings().library_fine_fee_category
		if not (category and flt(self.fine_amount) > 0 and issue.member_type == "Student"):
			return
		enr = get_active_enrollment(issue.member)
		if not enr:
			return
		inv = frappe.get_doc({
			"doctype": "Fee Invoice", "student": issue.member, "enrollment": enr.name, "posting_date": self.return_date,
			"due_date": self.return_date, "remarks": _("Library fine for {0} ({1})").format(issue.book_title, self.name),
			"items": [{"fee_category": category, "description": _("Library fine: {0}").format(issue.book_title),
				"amount": self.fine_amount}],
		})
		inv.flags.ignore_permissions = True
		inv.insert()
		self.db_set("fee_invoice", inv.name)
