# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Result calculation: totals, percentage, grade, pass/fail, rank and revisions."""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from school_management.utils import get_attendance_summary, get_grade, get_settings


def calculate_assessment(exam, assessment_doc):
	"""Return result values for one Student Assessment."""
	settings = get_settings()
	subject_rows, total_max, total_obt, any_fail, all_absent = [], 0.0, 0.0, False, True
	for m in assessment_doc.marks:
		mx = flt(m.maximum_marks)
		obt = 0.0 if cint(m.is_absent) else flt(m.obtained_marks)
		pct = flt(obt * 100 / mx, 2) if mx else 0
		g = get_grade(exam.grading_scale, pct)
		if cint(m.is_absent):
			res = "Absent"
		else:
			all_absent = False
			passed = obt >= flt(m.passing_marks) if flt(m.passing_marks) else g.is_pass
			res = "Pass" if passed else "Fail"
		if res != "Pass":
			any_fail = True
		subject_rows.append({"subject": m.subject, "maximum_marks": mx, "obtained_marks": obt, "percentage": pct,
			"grade": g.grade, "result": res})
		total_max += mx
		total_obt += obt
	percentage = flt(total_obt * 100 / total_max, 2) if total_max else 0
	overall = get_grade(exam.grading_scale, percentage)
	if all_absent and subject_rows:
		status = "Absent"
	elif cint(settings.fail_if_any_subject_failed) and any_fail:
		status = "Fail"
	else:
		status = "Pass" if overall.is_pass else "Fail"
	return frappe._dict(subject_rows=subject_rows, total_maximum_marks=total_max, total_obtained_marks=total_obt,
		percentage=percentage, grade=overall.grade, result_status=status)


def _attendance_window(exam):
	if exam.academic_term:
		return frappe.db.get_value("Academic Term", exam.academic_term, ["start_date", "end_date"])
	return frappe.db.get_value("Academic Year", exam.academic_year, ["start_date", "end_date"])


def generate_results(exam_name, students=None, reason=None):
	"""Create/update Student Result for every submitted assessment of the exam."""
	exam = frappe.get_doc("Exam Schedule", exam_name)
	filters = {"exam_schedule": exam.name, "docstatus": 1}
	if students:
		filters["student"] = ("in", students)
	start, end = _attendance_window(exam)
	count = 0
	for a in frappe.get_all("Student Assessment", filters=filters, pluck="name"):
		adoc = frappe.get_doc("Student Assessment", a)
		values = calculate_assessment(exam, adoc)
		name = frappe.db.get_value("Student Result", {"exam_schedule": exam.name, "student": adoc.student})
		res = frappe.get_doc("Student Result", name) if name else frappe.new_doc("Student Result")
		if name and res.publication_status in ("Approved", "Published") and (
			flt(res.total_obtained_marks) != flt(values.total_obtained_marks) or res.result_status != values.result_status
		):
			res.append("revisions", {
				"revision_no": cint(res.revision_count) + 1, "changed_on": now_datetime(), "changed_by": frappe.session.user,
				"previous_total": res.total_obtained_marks, "previous_percentage": res.percentage,
				"previous_grade": res.grade, "previous_result": res.result_status,
				"reason": reason or adoc.correction_reason or _("Recalculated"),
			})
			res.revision_count = cint(res.revision_count) + 1
		enr = frappe.db.get_value("Student Enrollment", adoc.enrollment, ["division", "roll_number"], as_dict=True) or {}
		att = get_attendance_summary(adoc.student, start, end, exam.academic_year)
		res.update({
			"student": adoc.student, "exam_schedule": exam.name, "enrollment": adoc.enrollment,
			"academic_year": exam.academic_year, "school_class": exam.school_class,
			"division": enr.get("division"), "roll_number": enr.get("roll_number"),
			"total_maximum_marks": values.total_maximum_marks, "total_obtained_marks": values.total_obtained_marks,
			"percentage": values.percentage, "grade": values.grade, "result_status": values.result_status,
			"attendance_percentage": att.percentage,
		})
		res.set("subject_results", values.subject_rows)
		if not name:
			res.publication_status = "Draft"
		res.flags.from_exam = True
		res.flags.ignore_permissions = True
		res.save()
		count += 1
	assign_ranks(exam)
	exam.db_set("results_generated_on", now_datetime())
	return count


def assign_ranks(exam):
	method = get_settings().rank_method or ""
	results = frappe.get_all("Student Result", filters={"exam_schedule": exam.name},
		fields=["name", "division", "percentage", "result_status"], order_by="percentage desc")
	if method.startswith("No"):
		for r in results:
			frappe.db.set_value("Student Result", r.name, "rank", 0, update_modified=False)
		return
	dense = method.startswith("Dense")
	by_div = {}
	for r in results:
		by_div.setdefault(r.division, []).append(r)
	for rows in by_div.values():
		rank, prev, position, dense_rank = 0, None, 0, 0
		for r in rows:
			position += 1
			if r.result_status == "Absent":
				frappe.db.set_value("Student Result", r.name, "rank", 0, update_modified=False)
				continue
			if flt(r.percentage) != prev:
				dense_rank += 1
				rank = dense_rank if dense else position
				prev = flt(r.percentage)
			frappe.db.set_value("Student Result", r.name, "rank", rank, update_modified=False)


def set_publication_status(exam_name, status):
	for name in frappe.get_all("Student Result", filters={"exam_schedule": exam_name}, pluck="name"):
		values = {"publication_status": status}
		if status == "Published":
			values["published_on"] = now_datetime()
		frappe.db.set_value("Student Result", name, values)
