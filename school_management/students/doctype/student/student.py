# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, date_diff, getdate, nowdate, today


class Student(Document):
	def validate(self):
		self.student_name = " ".join(filter(None, [self.first_name, self.middle_name, self.last_name]))
		self.validate_dob()
		self.validate_gr_number()
		self.validate_guardians()

	def validate_dob(self):
		if not self.date_of_birth:
			return
		age_days = date_diff(nowdate(), self.date_of_birth)
		if age_days <= 0:
			frappe.throw(_("Date of Birth must be in the past"))
		if age_days > 30 * 365:
			frappe.throw(_("Date of Birth gives an age above 30 years; please check"))
		if age_days < 365:
			frappe.msgprint(_("Student is less than 1 year old; please verify Date of Birth"), indicator="orange")

	def validate_gr_number(self):
		if not self.gr_number:
			return
		self.gr_number = self.gr_number.strip()
		filters = {"gr_number": self.gr_number, "name": ("!=", self.name)}
		if self.school:
			filters["school"] = self.school
		dup = frappe.db.get_value("Student", filters)
		if dup:
			frappe.throw(_("GR Number {0} is already used by {1}").format(frappe.bold(self.gr_number), dup))

	def validate_guardians(self):
		seen = set()
		for g in self.guardians:
			if g.guardian in seen:
				frappe.throw(_("Row {0}: Guardian {1} is repeated").format(g.idx, g.guardian_name or g.guardian))
			seen.add(g.guardian)
		primaries = [g for g in self.guardians if cint(g.is_primary)]
		if self.guardians and not primaries:
			self.guardians[0].is_primary = 1
		elif len(primaries) > 1:
			frappe.throw(_("Only one guardian can be primary"))

	def on_update(self):
		if self.user:
			user = frappe.get_doc("User", self.user)
			if "Student" not in [r.role for r in user.roles]:
				user.flags.ignore_permissions = True
				user.add_roles("Student")
		from school_management.fees.accounting import ensure_customer

		ensure_customer(self)

	def get_active_enrollment(self):
		from school_management.utils import get_active_enrollment

		return get_active_enrollment(self.name)


@frappe.whitelist()
def withdraw_student(student, new_status, leaving_date=None, reason=None, tc_number=None):
	"""Transfer / withdraw / mark alumni while keeping enrollment history."""
	if new_status not in ("Withdrawn", "Alumni", "Inactive"):
		frappe.throw(_("Invalid status"))
	doc = frappe.get_doc("Student", student)
	doc.check_permission("write")
	leaving_date = getdate(leaving_date or today())
	enr_status = "Transferred" if new_status == "Withdrawn" and tc_number else "Withdrawn"
	for enr in frappe.get_all("Student Enrollment", filters={"student": student, "status": "Active"}, pluck="name"):
		e = frappe.get_doc("Student Enrollment", enr)
		e.status = enr_status if new_status != "Alumni" else "Promoted"
		e.add_comment("Info", _("Status set to {0} on {1}: {2}").format(e.status, leaving_date, reason or ""))
		e.save()
	doc.student_status = new_status
	doc.leaving_date = leaving_date
	doc.leaving_reason = reason
	doc.tc_number = tc_number
	doc.save()
	doc.add_comment("Info", _("Student marked {0}. Reason: {1}").format(new_status, reason or "-"))
	return doc.name
