# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from school_management.utils import get_enrolled_students, validate_teacher_access


class MarksEntryTool(Document):
	pass


def _exam_subject(exam_schedule, subject):
	row = frappe.db.get_value("Exam Subject Row", {"parent": exam_schedule, "subject": subject},
		["maximum_marks", "passing_marks"], as_dict=True)
	if not row:
		frappe.throw(_("Subject {0} is not part of exam {1}").format(subject, exam_schedule))
	return row


@frappe.whitelist()
def get_students(exam_schedule, division, subject):
	exam = frappe.get_doc("Exam Schedule", exam_schedule)
	validate_teacher_access(exam.school_class, division, subject, exam.academic_year)
	es = _exam_subject(exam_schedule, subject)
	rows = []
	for s in get_enrolled_students(exam.academic_year, exam.school_class, division):
		a = frappe.db.get_value("Student Assessment",
			{"exam_schedule": exam_schedule, "student": s.student, "docstatus": ("<", 2)}, ["name", "docstatus"], as_dict=True)
		mark = frappe.db.get_value("Assessment Marks Row", {"parent": a.name, "subject": subject},
			["obtained_marks", "is_absent", "remarks"], as_dict=True) if a else None
		rows.append({"student": s.student, "student_name": s.student_name, "roll_number": s.roll_number,
			"obtained_marks": mark.obtained_marks if mark else None, "is_absent": mark.is_absent if mark else 0,
			"remarks": mark.remarks if mark else None, "student_assessment": a.name if a else None,
			"locked": cint(a.docstatus) == 1 if a else False})
	return {"maximum_marks": es.maximum_marks, "status": exam.status, "students": rows}


@frappe.whitelist()
def save_marks(exam_schedule, division, subject, rows, submit=0):
	"""Upsert draft Student Assessments for one subject. Optionally submit complete assessments."""
	rows = frappe.parse_json(rows)
	exam = frappe.get_doc("Exam Schedule", exam_schedule)
	if exam.status != "Marks Entry Open":
		frappe.throw(_("Marks entry is not open for this exam"))
	validate_teacher_access(exam.school_class, division, subject, exam.academic_year)
	es = _exam_subject(exam_schedule, subject)
	saved = submitted = skipped = 0
	for r in rows:
		if r.get("obtained_marks") in (None, "") and not cint(r.get("is_absent")):
			continue
		name = frappe.db.get_value("Student Assessment",
			{"exam_schedule": exam_schedule, "student": r["student"], "docstatus": ("<", 2)}, "name")
		doc = frappe.get_doc("Student Assessment", name) if name else frappe.get_doc(
			{"doctype": "Student Assessment", "exam_schedule": exam_schedule, "student": r["student"]})
		if doc.docstatus == 1:
			skipped += 1
			continue
		row = next((m for m in doc.marks if m.subject == subject), None) or doc.append("marks", {"subject": subject})
		row.maximum_marks = es.maximum_marks
		row.obtained_marks = flt(r.get("obtained_marks"))
		row.is_absent = cint(r.get("is_absent"))
		row.remarks = r.get("remarks")
		doc.flags.ignore_permissions = True  # access checked via teacher allocation above + in validate
		doc.save()
		saved += 1
		if cint(submit) and len(doc.marks) == len(exam.subjects):
			doc.submit()
			submitted += 1
	return {"saved": saved, "submitted": submitted, "skipped": skipped}
