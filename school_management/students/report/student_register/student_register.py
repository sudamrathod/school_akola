# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["1=1"], {}
	for key in ("academic_year", "school_class", "division", "status"):
		if filters.get(key):
			cond.append(f"e.{key} = %({key})s")
			values[key] = filters[key]
	data = frappe.db.sql(f"""
		select s.name as student, s.gr_number, s.student_name, s.date_of_birth, s.gender, e.school_class, e.division,
			e.roll_number, e.status, s.student_status,
			(select g.guardian_name from `tabStudent Guardian` sg join `tabGuardian` g on g.name = sg.guardian
				where sg.parent = s.name order by sg.is_primary desc limit 1) as guardian,
			(select g.mobile_number from `tabStudent Guardian` sg join `tabGuardian` g on g.name = sg.guardian
				where sg.parent = s.name order by sg.is_primary desc limit 1) as guardian_phone
		from `tabStudent Enrollment` e join `tabStudent` s on s.name = e.student
		where {" and ".join(cond)} order by e.school_class, e.division, e.roll_number""", values, as_dict=True)
	columns = [
		{"label": _("Student ID"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 150},
		{"label": _("GR No."), "fieldname": "gr_number", "width": 90},
		{"label": _("Name"), "fieldname": "student_name", "width": 180},
		{"label": _("DOB"), "fieldname": "date_of_birth", "fieldtype": "Date", "width": 100},
		{"label": _("Gender"), "fieldname": "gender", "width": 80},
		{"label": _("Class"), "fieldname": "school_class", "fieldtype": "Link", "options": "School Class", "width": 100},
		{"label": _("Division"), "fieldname": "division", "fieldtype": "Link", "options": "Division", "width": 110},
		{"label": _("Roll No."), "fieldname": "roll_number", "fieldtype": "Int", "width": 70},
		{"label": _("Enrollment Status"), "fieldname": "status", "width": 110},
		{"label": _("Guardian"), "fieldname": "guardian", "width": 160},
		{"label": _("Phone"), "fieldname": "guardian_phone", "width": 120},
	]
	return columns, data
