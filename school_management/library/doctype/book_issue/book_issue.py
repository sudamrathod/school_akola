# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, getdate

from school_management.library.doctype.book_copy.book_copy import set_copy_status
from school_management.utils import get_settings


class BookIssue(Document):
	def validate(self):
		settings = get_settings()
		self.member_name = frappe.db.get_value(self.member_type, self.member,
			"student_name" if self.member_type == "Student" else "teacher_name")
		if not self.due_date:
			self.due_date = add_days(self.issue_date, cint(settings.library_loan_days) or 14)
		if getdate(self.due_date) < getdate(self.issue_date):
			frappe.throw(_("Due Date cannot be before Issue Date"))
		if self.docstatus == 0:
			self.validate_availability()
			self.validate_limit(settings)

	def validate_availability(self):
		status = frappe.db.get_value("Book Copy", self.book_copy, "status")
		if status != "Available":
			frappe.throw(_("Copy {0} is not available (status: {1})").format(self.book_copy, status), title=_("Not Available"))
		open_issue = frappe.db.exists("Book Issue", {"book_copy": self.book_copy, "docstatus": 1, "status": "Issued"})
		if open_issue:
			frappe.throw(_("Copy {0} is already issued in {1}").format(self.book_copy, open_issue))
		if self.member_type == "Student":
			status = frappe.db.get_value("Student", self.member, "student_status")
			if status != "Active":
				frappe.throw(_("Student is {0}").format(status))

	def validate_limit(self, settings):
		limit = cint(settings.library_max_books_student if self.member_type == "Student" else settings.library_max_books_teacher)
		if not limit:
			return
		current = frappe.db.count("Book Issue", {"member_type": self.member_type, "member": self.member,
			"docstatus": 1, "status": "Issued"})
		if current >= limit:
			frappe.throw(_("{0} already has {1} book(s) issued (limit {2})").format(self.member_name, current, limit),
				title=_("Borrowing Limit Reached"))

	def before_submit(self):
		self.validate_availability()

	def on_submit(self):
		set_copy_status(self.book_copy, "Issued")

	def on_cancel(self):
		if frappe.db.exists("Book Return", {"book_issue": self.name, "docstatus": 1}):
			frappe.throw(_("Cancel the Book Return first"))
		set_copy_status(self.book_copy, "Available")

	@frappe.whitelist()
	def renew(self):
		self.check_permission("write")
		settings = get_settings()
		if self.status != "Issued":
			frappe.throw(_("Only issued books can be renewed"))
		if cint(self.renewal_count) >= cint(settings.library_max_renewals):
			frappe.throw(_("Maximum renewals ({0}) reached").format(settings.library_max_renewals))
		new_due = add_days(max(getdate(self.due_date), getdate()), cint(settings.library_loan_days) or 14)
		self.db_set({"due_date": new_due, "renewal_count": cint(self.renewal_count) + 1})
		self.add_comment("Info", _("Renewed until {0}").format(frappe.format(new_due, "Date")))
		return new_due
