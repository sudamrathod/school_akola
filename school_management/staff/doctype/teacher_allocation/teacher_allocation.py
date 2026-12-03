# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from school_management.utils import validate_division_class


class TeacherAllocation(Document):
	def validate(self):
		validate_division_class(self.division, self.school_class)
		dup = frappe.db.exists(
			"Teacher Allocation",
			{
				"academic_year": self.academic_year,
				"teacher": self.teacher,
				"school_class": self.school_class,
				"division": self.division or ("is", "not set"),
				"subject": self.subject,
				"name": ("!=", self.name),
			},
		)
		if dup:
			frappe.throw(_("This allocation already exists: {0}").format(dup))
