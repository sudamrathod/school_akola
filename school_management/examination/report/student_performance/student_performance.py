# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {"student": filters.student}
	if filters.academic_year:
		f["academic_year"] = filters.academic_year
	results = frappe.get_all("Student Result", filters=f, fields=["name", "exam_schedule", "exam_name", "academic_year",
		"percentage", "grade", "result_status", "rank"], order_by="creation")
	data, subjects = [], []
	for r in results:
		row = {"exam": r.exam_name, "exam_schedule": r.exam_schedule, "academic_year": r.academic_year,
			"percentage": r.percentage, "grade": r.grade, "result_status": r.result_status, "rank": r.rank}
		for m in frappe.get_all("Result Subject Row", filters={"parent": r.name}, fields=["subject", "percentage"]):
			row[frappe.scrub(m.subject)] = m.percentage
			if m.subject not in subjects:
				subjects.append(m.subject)
		data.append(row)
	columns = [
		{"label": _("Exam"), "fieldname": "exam", "width": 180},
		{"label": _("Year"), "fieldname": "academic_year", "width": 90},
	] + [{"label": f"{s} %", "fieldname": frappe.scrub(s), "fieldtype": "Percent", "width": 100} for s in subjects] + [
		{"label": _("Overall %"), "fieldname": "percentage", "fieldtype": "Percent", "width": 90},
		{"label": _("Grade"), "fieldname": "grade", "width": 70},
		{"label": _("Result"), "fieldname": "result_status", "width": 70},
		{"label": _("Rank"), "fieldname": "rank", "fieldtype": "Int", "width": 60},
	]
	chart = {"data": {"labels": [d["exam"] for d in data], "datasets": [{"name": s, "values": [flt(d.get(frappe.scrub(s))) for d in data]}
		for s in subjects] + [{"name": _("Overall"), "values": [flt(d["percentage"]) for d in data]}]}, "type": "line"}
	return columns, data, None, chart
