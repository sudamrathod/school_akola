# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime

from school_management.utils import get_students_for_user, has_any_role, is_portal_user


class HomeworkSubmission(Document):
	def validate(self):
		hw = frappe.db.get_value("Homework", self.homework,
			["docstatus", "academic_year", "school_class", "division", "due_date", "max_score", "homework_status"], as_dict=True)
		if hw.docstatus != 1:
			frappe.throw(_("Homework {0} is not published").format(self.homework))
		enrolled = frappe.db.exists("Student Enrollment", {"student": self.student, "academic_year": hw.academic_year,
			"division": hw.division, "status": ("in", ("Active", "Promoted"))})
		if not enrolled:
			frappe.throw(_("Student is not part of the homework's division"))
		dup = frappe.db.exists("Homework Submission", {"homework": self.homework, "student": self.student, "name": ("!=", self.name)})
		if dup:
			frappe.throw(_("A submission already exists: {0}").format(dup))
		if is_portal_user() and self.student not in get_students_for_user():
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		if hw.max_score and flt(self.score) > flt(hw.max_score):
			frappe.throw(_("Score cannot exceed {0}").format(hw.max_score))
		has_content = bool((self.content or "").strip() or self.attachment)
		if has_content and not self.submitted_on:
			if hw.homework_status == "Closed":
				frappe.throw(_("Homework is closed for submissions"))
			self.submitted_on = now_datetime()
			self.is_late = 1 if getdate(self.submitted_on) > getdate(hw.due_date) else 0
		if self.score is not None and (self.feedback or flt(self.score)) and has_any_role({"Teacher", "Class Teacher", "School Admin", "Principal", "System Manager"}):
			self.status = "Reviewed"
			self.reviewed_by = self.reviewed_by or frappe.session.user
			self.reviewed_on = self.reviewed_on or now_datetime()
		elif self.submitted_on:
			self.status = "Late" if self.is_late else "Submitted"
		else:
			self.status = "Not Submitted"
