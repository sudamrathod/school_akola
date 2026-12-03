# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


from school_management.utils import compute_attendance_percentage, get_settings


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["sa.docstatus = 1"], {}
	for key, col in (("academic_year", "sa.academic_year"), ("school_class", "sa.school_class"),
			("division", "sa.division"), ("student", "ar.student")):
		if filters.get(key):
			cond.append(f"{col} = %({key})s")
			values[key] = filters[key]
	if filters.from_date:
		cond.append("sa.attendance_date >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.to_date:
		cond.append("sa.attendance_date <= %(to_date)s")
		values["to_date"] = filters.to_date
	rows = frappe.db.sql(f"""select ar.student, ar.student_name, sa.division, ar.attendance_status as s, count(*) as c
		from `tabAttendance Row` ar join `tabStudent Attendance` sa on sa.name = ar.parent
		where {" and ".join(cond)} group by ar.student, ar.student_name, sa.division, ar.attendance_status""", values, as_dict=True)
	by = {}
	for r in rows:
		st = by.setdefault(r.student, {"student": r.student, "student_name": r.student_name, "division": r.division, "_c": {}})
		st["_c"][r.s] = st["_c"].get(r.s, 0) + r.c
	threshold = flt(get_settings().minimum_attendance_percentage)
	data = []
	for st in by.values():
		s = compute_attendance_percentage(st.pop("_c"))
		st.update({"present": s.present, "late": s.late, "half_day": s.half_day, "absent": s.absent, "leave": s.leave,
			"total": s.total, "percentage": s.percentage, "below": 1 if s.percentage < threshold else 0})
		if not filters.below_threshold or st["below"]:
			data.append(st)
	data.sort(key=lambda x: x["percentage"])
	columns = [
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 140},
		{"label": _("Name"), "fieldname": "student_name", "width": 170},
		{"label": _("Division"), "fieldname": "division", "width": 100},
		{"label": _("Present"), "fieldname": "present", "fieldtype": "Int", "width": 75},
		{"label": _("Late"), "fieldname": "late", "fieldtype": "Int", "width": 60},
		{"label": _("Half Day"), "fieldname": "half_day", "fieldtype": "Int", "width": 75},
		{"label": _("Absent"), "fieldname": "absent", "fieldtype": "Int", "width": 70},
		{"label": _("Leave"), "fieldname": "leave", "fieldtype": "Int", "width": 60},
		{"label": _("Working Days"), "fieldname": "total", "fieldtype": "Int", "width": 100},
		{"label": _("Attendance %"), "fieldname": "percentage", "fieldtype": "Percent", "width": 100},
		{"label": _("Below Minimum"), "fieldname": "below", "fieldtype": "Check", "width": 100},
	]
	return columns, data
