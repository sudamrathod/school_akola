# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from school_management.utils import get_enrolled_students, validate_division_class


class StudentPromotion(Document):
	def validate(self):
		validate_division_class(self.from_division, self.from_class)
		validate_division_class(self.to_division, self.to_class)
		if self.from_academic_year == self.to_academic_year:
			frappe.throw(_("Target Academic Year must differ from the source year"))
		from_start = frappe.db.get_value("Academic Year", self.from_academic_year, "start_date")
		to_start = frappe.db.get_value("Academic Year", self.to_academic_year, "start_date")
		if to_start <= from_start:
			frappe.throw(_("Target Academic Year must be after the source year"))
		if not self.students:
			frappe.throw(_("Add students to promote"))
		seen = set()
		for row in self.students:
			if row.enrollment in seen:
				frappe.throw(_("Row {0}: duplicate enrollment {1}").format(row.idx, row.enrollment))
			seen.add(row.enrollment)
			enr = frappe.db.get_value("Student Enrollment", row.enrollment, ["status", "academic_year", "school_class"], as_dict=True)
			if enr.academic_year != self.from_academic_year or enr.school_class != self.from_class:
				frappe.throw(_("Row {0}: enrollment {1} is not in {2} / {3}").format(row.idx, row.enrollment, self.from_academic_year, self.from_class))
			if enr.status != "Active":
				frappe.throw(_("Row {0}: enrollment {1} is not Active").format(row.idx, row.enrollment))

	@frappe.whitelist()
	def get_students(self):
		self.set("students", [])
		for s in get_enrolled_students(self.from_academic_year, self.from_class, self.from_division):
			self.append("students", {"enrollment": s.enrollment, "student": s.student, "student_name": s.student_name,
				"roll_number": s.roll_number, "action": "Promote"})
		return self.students

	def get_target_division(self, current_division):
		if self.to_division:
			return self.to_division
		div_name = frappe.db.get_value("Division", current_division, "division_name")
		target = frappe.db.get_value("Division", {"school_class": self.to_class, "division_name": div_name})
		if not target:
			frappe.throw(_("No division {0} found in class {1}; set Target Division").format(div_name, self.to_class))
		return target

	def on_submit(self):
		fee_structure = frappe.db.get_value(
			"Fee Structure", {"academic_year": self.to_academic_year, "school_class": self.to_class, "docstatus": 1}
		)
		for row in self.students:
			old = frappe.get_doc("Student Enrollment", row.enrollment)
			if row.action == "Withdraw":
				old.status = "Withdrawn"
				old.save()
				continue
			target_class = self.to_class if row.action == "Promote" else old.school_class
			target_division = self.get_target_division(old.division) if row.action == "Promote" else old.division
			new = frappe.get_doc({
				"doctype": "Student Enrollment",
				"student": old.student,
				"academic_year": self.to_academic_year,
				"school_class": target_class,
				"division": target_division,
				"enrollment_date": self.promotion_date,
				"status": "Active",
				"promoted_from": old.name,
				"school": old.school,
				"fee_structure": fee_structure if row.action == "Promote" else None,
				"remarks": _("Created by {0} ({1})").format(self.name, row.action),
			})
			old.status = "Promoted"
			old.save()
			new.insert()
			row.db_set("new_enrollment", new.name)

	def on_cancel(self):
		for row in self.students:
			if row.new_enrollment:
				frappe.delete_doc("Student Enrollment", row.new_enrollment)
				row.db_set("new_enrollment", None)
			old = frappe.get_doc("Student Enrollment", row.enrollment)
			if old.status in ("Promoted", "Withdrawn"):
				old.status = "Active"
				old.save()
