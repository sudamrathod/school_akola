# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from school_management.examination.results import generate_results
from school_management.utils import get_grade, is_privileged, validate_teacher_access

LOCKED_EXAM_STATES = ("Marks Submitted", "Reviewed", "Approved", "Published")


class StudentAssessment(Document):
	def validate(self):
		self.exam = frappe.get_doc("Exam Schedule", self.exam_schedule)
		self.academic_year = self.exam.academic_year
		self.school_class = self.exam.school_class
		self.exam_name = self.exam.exam_name
		self.validate_exam_open()
		self.set_enrollment()
		self.validate_duplicate()
		self.validate_marks()
		if self.amended_from and not (self.correction_reason or "").strip():
			frappe.throw(_("Correction Reason is mandatory for amended marks"))

	def validate_exam_open(self):
		if self.exam.status == "Marks Entry Open":
			return
		if self.amended_from and self.exam.status in LOCKED_EXAM_STATES and is_privileged():
			return  # authorised amendment after submission / publication
		frappe.throw(_("Marks entry is not open for exam {0} (status: {1})").format(self.exam_schedule, self.exam.status),
			title=_("Marks Entry Closed"))

	def set_enrollment(self):
		enr = frappe.db.get_value("Student Enrollment",
			{"student": self.student, "academic_year": self.academic_year, "school_class": self.school_class,
				"status": ("in", ("Active", "Promoted"))},
			["name", "division"], as_dict=True)
		if not enr:
			frappe.throw(_("Student {0} is not enrolled in {1} for {2}").format(self.student, self.school_class, self.academic_year))
		self.enrollment = enr.name
		self.division = enr.division

	def validate_duplicate(self):
		dup = frappe.db.get_value("Student Assessment", {
			"exam_schedule": self.exam_schedule, "student": self.student, "docstatus": ("<", 2),
			"name": ("not in", [self.name, self.amended_from or ""])})
		if dup:
			frappe.throw(_("Assessment already exists for this student and exam: {0}").format(
				frappe.get_desk_link("Student Assessment", dup)))

	def validate_marks(self):
		exam_subjects = {r.subject: r for r in self.exam.subjects}
		previous = self.get_doc_before_save()
		old = {r.subject: (flt(r.obtained_marks), cint(r.is_absent)) for r in previous.marks} if previous else {}
		seen = set()
		total_max = total_obt = 0
		for row in self.marks:
			if row.subject in seen:
				frappe.throw(_("Row {0}: Subject {1} is repeated").format(row.idx, row.subject))
			seen.add(row.subject)
			es = exam_subjects.get(row.subject)
			if not es:
				frappe.throw(_("Row {0}: Subject {1} is not part of exam {2}").format(row.idx, row.subject, self.exam_schedule))
			row.maximum_marks = es.maximum_marks
			row.passing_marks = es.passing_marks
			if cint(row.is_absent):
				row.obtained_marks = 0
			if flt(row.obtained_marks) < 0 or flt(row.obtained_marks) > flt(row.maximum_marks):
				frappe.throw(_("Row {0}: Marks for {1} must be between 0 and {2}").format(
					row.idx, row.subject, flt(row.maximum_marks)), title=_("Invalid Marks"))
			if old.get(row.subject) != (flt(row.obtained_marks), cint(row.is_absent)):
				validate_teacher_access(self.school_class, self.division, row.subject, self.academic_year)
				row.entered_by = frappe.session.user
			pct = flt(row.obtained_marks) * 100 / flt(row.maximum_marks)
			row.grade = "AB" if cint(row.is_absent) else get_grade(self.exam.grading_scale, pct).grade
			total_max += flt(row.maximum_marks)
			total_obt += flt(row.obtained_marks)
		self.total_maximum_marks = total_max
		self.total_obtained_marks = total_obt
		self.percentage = flt(total_obt * 100 / total_max, 2) if total_max else 0

	def before_submit(self):
		missing = [r.subject for r in self.exam.subjects if r.subject not in {m.subject for m in self.marks}]
		if missing:
			frappe.throw(_("Marks missing for: {0}").format(", ".join(missing)))

	def on_submit(self):
		if self.amended_from and self.exam.status in LOCKED_EXAM_STATES:
			generate_results(self.exam_schedule, students=[self.student], reason=self.correction_reason)

	@frappe.whitelist()
	def get_subjects(self):
		existing = {r.subject for r in self.marks}
		exam = frappe.get_doc("Exam Schedule", self.exam_schedule)
		for r in exam.subjects:
			if r.subject not in existing:
				self.append("marks", {"subject": r.subject, "maximum_marks": r.maximum_marks, "passing_marks": r.passing_marks})
		return self.marks
