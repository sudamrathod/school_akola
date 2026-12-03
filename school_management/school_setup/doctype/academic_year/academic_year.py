# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate


class AcademicYear(Document):
	def validate(self):
		if getdate(self.start_date) >= getdate(self.end_date):
			frappe.throw(_("Start Date must be before End Date"))
		self.validate_overlap()

	def validate_overlap(self):
		settings = frappe.get_single("School Settings")
		if not cint(settings.prevent_overlapping_academic_years) or self.status == "Closed":
			return
		overlap = frappe.db.sql(
			"""select name from `tabAcademic Year`
			where school=%(school)s and name!=%(name)s and status!='Closed'
			and start_date <= %(end)s and end_date >= %(start)s""",
			{"school": self.school, "name": self.name or "", "start": self.start_date, "end": self.end_date},
		)
		if overlap:
			frappe.throw(
				_("Academic Year {0} overlaps with {1} for School {2}").format(
					frappe.bold(self.name or self.academic_year_name), frappe.bold(overlap[0][0]), self.school
				),
				title=_("Overlapping Academic Year"),
			)

	def on_update(self):
		frappe.clear_cache(doctype="School Settings")
