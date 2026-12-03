# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class AcademicTerm(Document):
	def validate(self):
		if getdate(self.start_date) >= getdate(self.end_date):
			frappe.throw(_("Start Date must be before End Date"))
		year = frappe.db.get_value("Academic Year", self.academic_year, ["start_date", "end_date"], as_dict=True)
		if getdate(self.start_date) < getdate(year.start_date) or getdate(self.end_date) > getdate(year.end_date):
			frappe.throw(
				_("Term dates must be within Academic Year {0} ({1} to {2})").format(
					self.academic_year, frappe.format(year.start_date, "Date"), frappe.format(year.end_date, "Date")
				)
			)
		overlap = frappe.db.sql(
			"""select name from `tabAcademic Term` where academic_year=%s and name!=%s
			and start_date <= %s and end_date >= %s""",
			(self.academic_year, self.name or "", self.end_date, self.start_date),
		)
		if overlap:
			frappe.throw(_("Term overlaps with {0}").format(frappe.bold(overlap[0][0])))
