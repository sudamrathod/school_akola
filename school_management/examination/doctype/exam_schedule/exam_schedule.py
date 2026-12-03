# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_time, now_datetime

from school_management.examination.results import generate_results, set_publication_status
from school_management.utils import get_enrolled_students, notify_guardians

STATUS_ORDER = ["Scheduled", "Marks Entry Open", "Marks Submitted", "Reviewed", "Approved", "Published"]
RESULT_STATUS = {"Reviewed": "Under Review", "Approved": "Approved", "Published": "Published"}


class ExamSchedule(Document):
	def validate(self):
		self.validate_subjects()
		self.validate_term()
		previous = self.get_doc_before_save()
		self._old_status = previous.status if previous else None
		if previous and previous.status != self.status:
			self.validate_transition(previous.status)
		if previous and previous.status != "Scheduled":
			self.validate_locked_marks(previous)

	def validate_term(self):
		if self.academic_term and frappe.db.get_value("Academic Term", self.academic_term, "academic_year") != self.academic_year:
			frappe.throw(_("Academic Term does not belong to {0}").format(self.academic_year))

	def validate_subjects(self):
		seen = set()
		for row in self.subjects:
			if row.subject in seen:
				frappe.throw(_("Row {0}: Subject {1} is repeated").format(row.idx, row.subject))
			seen.add(row.subject)
			if flt(row.maximum_marks) <= 0:
				frappe.throw(_("Row {0}: Maximum Marks must be greater than zero").format(row.idx))
			if not 0 <= flt(row.passing_marks) <= flt(row.maximum_marks):
				frappe.throw(_("Row {0}: Passing Marks must be between 0 and Maximum Marks").format(row.idx))
			if row.start_time and row.end_time and get_time(row.start_time) >= get_time(row.end_time):
				frappe.throw(_("Row {0}: Start Time must be before End Time").format(row.idx))
		# room / invigilator clashes inside the schedule
		rows = [r for r in self.subjects if r.exam_date and r.start_time and r.end_time]
		for i, a in enumerate(rows):
			for b in rows[i + 1:]:
				if a.exam_date != b.exam_date:
					continue
				if get_time(a.start_time) < get_time(b.end_time) and get_time(b.start_time) < get_time(a.end_time):
					if a.invigilator and a.invigilator == b.invigilator:
						frappe.throw(_("Invigilator {0} has overlapping exams (rows {1}, {2})").format(a.invigilator, a.idx, b.idx))
					if a.room and a.room == b.room:
						frappe.throw(_("Room {0} has overlapping exams (rows {1}, {2})").format(a.room, a.idx, b.idx))
					frappe.throw(_("Rows {0} and {1} overlap for the same class").format(a.idx, b.idx))

	def validate_locked_marks(self, previous):
		old = {r.subject: (flt(r.maximum_marks), flt(r.passing_marks)) for r in previous.subjects}
		new = {r.subject: (flt(r.maximum_marks), flt(r.passing_marks)) for r in self.subjects}
		if old != new:
			frappe.throw(_("Subjects and marks cannot be changed after marks entry has opened"))

	def validate_transition(self, old):
		if old == "Published" and not self.flags.ignore_lock:
			frappe.throw(_("Published exams are locked. Use an assessment amendment for corrections."))
		if STATUS_ORDER.index(self.status) < STATUS_ORDER.index(old) and not self.flags.ignore_lock:
			frappe.throw(_("Exam status cannot move back from {0} to {1}").format(old, self.status))
		if self.status == "Marks Submitted":
			self.check_marks_complete()

	def check_marks_complete(self):
		students = get_enrolled_students(self.academic_year, self.school_class)
		done = set(frappe.get_all("Student Assessment", filters={"exam_schedule": self.name, "docstatus": 1}, pluck="student"))
		missing = [s.student_name for s in students if s.student not in done]
		drafts = frappe.db.count("Student Assessment", {"exam_schedule": self.name, "docstatus": 0})
		if drafts:
			frappe.throw(_("{0} assessment(s) are still in draft. Submit them first.").format(drafts))
		if missing:
			frappe.throw(_("Submitted marks are missing for {0} student(s): {1}").format(
				len(missing), ", ".join(missing[:10]) + ("..." if len(missing) > 10 else "")), title=_("Marks Incomplete"))

	def on_update(self):
		if self._old_status == self.status:
			return
		if self.status == "Marks Submitted":
			count = generate_results(self.name)
			frappe.msgprint(_("{0} result(s) generated").format(count), alert=True)
		if self.status in RESULT_STATUS:
			set_publication_status(self.name, RESULT_STATUS[self.status])
		if self.status == "Published":
			self.db_set("published_on", now_datetime())
			frappe.enqueue(notify_results_published, exam=self.name, enqueue_after_commit=True)

	@frappe.whitelist()
	def regenerate_results(self):
		if self.status not in ("Marks Submitted", "Reviewed"):
			frappe.throw(_("Results can be regenerated only before approval"))
		self.check_permission("write")
		return generate_results(self.name)


def notify_results_published(exam):
	doc = frappe.get_doc("Exam Schedule", exam)
	for r in frappe.get_all("Student Result", filters={"exam_schedule": exam}, fields=["student", "student_name"]):
		notify_guardians(
			r.student,
			_("Result published: {0}").format(doc.exam_name),
			_("Dear Parent,<br><br>The result of <b>{0}</b> for {1} has been published. Please log in to the school portal to view it.").format(
				doc.exam_name, r.student_name),
			"Exam Schedule", exam)


@frappe.whitelist()
def get_exam_subjects(exam_schedule):
	return frappe.get_all("Exam Subject Row", filters={"parent": exam_schedule, "parenttype": "Exam Schedule"},
		fields=["subject", "maximum_marks", "passing_marks"], order_by="idx")
