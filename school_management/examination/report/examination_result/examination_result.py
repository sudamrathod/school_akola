# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	exam = frappe.get_doc("Exam Schedule", filters.exam_schedule)
	f = {"exam_schedule": exam.name}
	if filters.division:
		f["division"] = filters.division
	if filters.result_status:
		f["result_status"] = filters.result_status
	results = frappe.get_all("Student Result", filters=f, order_by="division, roll_number",
		fields=["name", "student", "student_name", "division", "roll_number", "total_obtained_marks", "total_maximum_marks",
			"percentage", "grade", "result_status", "rank", "publication_status"])
	subjects = [s.subject for s in exam.subjects]
	marks = frappe.get_all("Result Subject Row", filters={"parent": ("in", [r.name for r in results] or [""])},
		fields=["parent", "subject", "obtained_marks", "grade", "result"])
	by = {}
	for m in marks:
		by.setdefault(m.parent, {})[m.subject] = m
	data = []
	for r in results:
		row = dict(r)
		for s in subjects:
			m = by.get(r.name, {}).get(s)
			row[frappe.scrub(s)] = (f"{flt(m.obtained_marks):g} ({m.grade})" if m.result != "Absent" else "AB") if m else ""
		data.append(row)
	columns = [
		{"label": _("Division"), "fieldname": "division", "width": 100},
		{"label": _("Roll"), "fieldname": "roll_number", "fieldtype": "Int", "width": 55},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 130},
		{"label": _("Name"), "fieldname": "student_name", "width": 160},
	] + [{"label": s, "fieldname": frappe.scrub(s), "width": 100} for s in subjects] + [
		{"label": _("Total"), "fieldname": "total_obtained_marks", "fieldtype": "Float", "width": 80},
		{"label": _("Max"), "fieldname": "total_maximum_marks", "fieldtype": "Float", "width": 70},
		{"label": _("%"), "fieldname": "percentage", "fieldtype": "Percent", "width": 75},
		{"label": _("Grade"), "fieldname": "grade", "width": 65},
		{"label": _("Result"), "fieldname": "result_status", "width": 70},
		{"label": _("Rank"), "fieldname": "rank", "fieldtype": "Int", "width": 60},
		{"label": _("Publication"), "fieldname": "publication_status", "width": 100},
		{"label": _("Result Doc"), "fieldname": "name", "fieldtype": "Link", "options": "Student Result", "width": 140},
	]
	passed = len([d for d in data if d["result_status"] == "Pass"])
	summary = [{"label": _("Students"), "value": len(data), "datatype": "Int"},
		{"label": _("Passed"), "value": passed, "datatype": "Int", "indicator": "green"},
		{"label": _("Pass %"), "value": flt(passed * 100 / len(data), 1) if data else 0, "datatype": "Percent", "indicator": "blue"}]
	return columns, data, None, None, summary
