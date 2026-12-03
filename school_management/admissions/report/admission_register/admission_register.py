# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {}
	if filters.from_date and filters.to_date:
		f["application_date"] = ("between", [filters.from_date, filters.to_date])
	for key in ("status", "applying_for_class", "academic_year"):
		if filters.get(key):
			f[key] = filters[key]
	data = frappe.get_all("Student Admission", filters=f, order_by="application_date desc",
		fields=["name", "application_date", "applicant_name", "date_of_birth", "applying_for_class", "academic_year",
			"status", "decision_date", "decision_remarks", "review_remarks", "student"])
	columns = [
		{"label": _("Application No."), "fieldname": "name", "fieldtype": "Link", "options": "Student Admission", "width": 150},
		{"label": _("Date"), "fieldname": "application_date", "fieldtype": "Date", "width": 100},
		{"label": _("Applicant"), "fieldname": "applicant_name", "width": 180},
		{"label": _("DOB"), "fieldname": "date_of_birth", "fieldtype": "Date", "width": 100},
		{"label": _("Class Applied"), "fieldname": "applying_for_class", "width": 110},
		{"label": _("Year"), "fieldname": "academic_year", "width": 90},
		{"label": _("Decision"), "fieldname": "status", "width": 110},
		{"label": _("Decision Date"), "fieldname": "decision_date", "fieldtype": "Date", "width": 100},
		{"label": _("Remarks"), "fieldname": "decision_remarks", "width": 200},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 140},
	]
	status_counts = {}
	for d in data:
		status_counts[d.status] = status_counts.get(d.status, 0) + 1
	chart = {"data": {"labels": list(status_counts), "datasets": [{"values": list(status_counts.values())}]}, "type": "pie"}
	return columns, data, None, chart
