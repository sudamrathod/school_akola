# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time, getdate, nowdate


class TeacherAttendance(Document):
	def validate(self):
		if getdate(self.attendance_date) > getdate(nowdate()):
			frappe.throw(_("Attendance cannot be marked for a future date"))
		if self.in_time and self.out_time and get_time(self.in_time) > get_time(self.out_time):
			frappe.throw(_("In Time cannot be after Out Time"))
		dup = frappe.db.exists(
			"Teacher Attendance",
			{"teacher": self.teacher, "attendance_date": self.attendance_date, "docstatus": ("<", 2), "name": ("!=", self.name)},
		)
		if dup:
			frappe.throw(_("Attendance for {0} on {1} already exists: {2}").format(self.teacher_name, self.attendance_date, dup))
