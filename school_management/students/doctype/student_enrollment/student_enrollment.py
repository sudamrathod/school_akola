# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate

from school_management.utils import get_settings, validate_division_class


class StudentEnrollment(Document):
	def validate(self):
		validate_division_class(self.division, self.school_class)
		self.validate_dates()
		self.validate_student_status()
		self.validate_duplicate_active()
		self.set_roll_number()
		self.validate_roll_number()
		self.validate_fee_structure()
		self.validate_capacity()
		if not self.school:
			self.school = frappe.db.get_value("Academic Year", self.academic_year, "school")

	def validate_dates(self):
		start, end = frappe.db.get_value("Academic Year", self.academic_year, ["start_date", "end_date"])
		if self.enrollment_date and getdate(self.enrollment_date) > getdate(end):
			frappe.throw(_("Enrollment Date cannot be after the end of Academic Year {0}").format(self.academic_year))

	def validate_student_status(self):
		if self.status == "Active":
			status = frappe.db.get_value("Student", self.student, "student_status")
			if status in ("Withdrawn", "Alumni"):
				frappe.throw(_("Student {0} is {1}; cannot create an active enrollment").format(self.student, status))

	def validate_duplicate_active(self):
		if self.status != "Active" or cint(get_settings().allow_multiple_enrollments_per_year):
			return
		dup = frappe.db.get_value(
			"Student Enrollment",
			{"student": self.student, "academic_year": self.academic_year, "status": "Active", "name": ("!=", self.name)},
		)
		if dup:
			frappe.throw(
				_("Student {0} already has an active enrollment {1} in {2}").format(
					frappe.bold(self.student_name or self.student), frappe.get_desk_link("Student Enrollment", dup), self.academic_year
				),
				title=_("Duplicate Enrollment"),
			)

	def set_roll_number(self):
		if self.roll_number or self.status != "Active":
			return
		current = frappe.db.sql(
			"""select max(roll_number) from `tabStudent Enrollment`
			where academic_year=%s and school_class=%s and division=%s and status='Active'""",
			(self.academic_year, self.school_class, self.division),
		)[0][0]
		self.roll_number = cint(current) + 1

	def validate_roll_number(self):
		if not self.roll_number:
			return
		dup = frappe.db.get_value(
			"Student Enrollment",
			{
				"academic_year": self.academic_year,
				"school_class": self.school_class,
				"division": self.division,
				"roll_number": self.roll_number,
				"status": ("in", ("Active", "Draft")),
				"name": ("!=", self.name),
			},
			"student_name",
		)
		if dup:
			frappe.throw(_("Roll Number {0} is already assigned to {1} in {2}").format(self.roll_number, dup, self.division))

	def validate_fee_structure(self):
		if not self.fee_structure:
			return
		fs = frappe.db.get_value("Fee Structure", self.fee_structure, ["academic_year", "school_class", "docstatus"], as_dict=True)
		if fs.academic_year != self.academic_year or fs.school_class != self.school_class:
			frappe.throw(_("Fee Structure {0} is not for {1} / {2}").format(self.fee_structure, self.academic_year, self.school_class))
		if fs.docstatus != 1:
			frappe.throw(_("Fee Structure {0} must be submitted").format(self.fee_structure))

	def validate_capacity(self):
		if self.status != "Active":
			return
		capacity = cint(frappe.db.get_value("Division", self.division, "capacity"))
		if not capacity:
			return
		count = frappe.db.count(
			"Student Enrollment",
			{"academic_year": self.academic_year, "division": self.division, "status": "Active", "name": ("!=", self.name)},
		)
		if count >= capacity:
			frappe.throw(_("Division {0} is full (capacity {1})").format(self.division, capacity), title=_("Capacity Reached"))
