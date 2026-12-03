# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from school_management.utils import (
	get_enrolled_students,
	get_teacher_for_user,
	is_privileged,
	notify_guardians,
	validate_division_class,
	validate_teacher_access,
)


class Homework(Document):
	def validate(self):
		validate_division_class(self.division, self.school_class)
		if getdate(self.due_date) < getdate(self.assigned_date):
			frappe.throw(_("Due Date cannot be before Assigned Date"))
		if not self.teacher:
			self.teacher = get_teacher_for_user()
		if not is_privileged():
			own = get_teacher_for_user()
			if own and self.teacher != own:
				frappe.throw(_("You can create homework only as yourself"))
		validate_teacher_access(self.school_class, self.division, self.subject, self.academic_year)

	def on_submit(self):
		self.db_set("homework_status", "Open")
		frappe.enqueue(create_submission_placeholders_and_notify, homework=self.name, enqueue_after_commit=True)

	def on_cancel(self):
		self.db_set("homework_status", "Closed")


def create_submission_placeholders_and_notify(homework):
	hw = frappe.get_doc("Homework", homework)
	for s in get_enrolled_students(hw.academic_year, hw.school_class, hw.division):
		if not frappe.db.exists("Homework Submission", {"homework": hw.name, "student": s.student}):
			frappe.get_doc({"doctype": "Homework Submission", "homework": hw.name, "student": s.student,
				"status": "Not Submitted"}).insert(ignore_permissions=True)
		notify_guardians(s.student, _("Homework: {0} ({1})").format(hw.title, hw.subject),
			_("New homework <b>{0}</b> for {1} is due on {2}.").format(hw.title, hw.subject, frappe.format(hw.due_date, "Date")),
			"Homework", hw.name)
