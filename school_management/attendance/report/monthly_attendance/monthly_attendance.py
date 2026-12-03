# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


import calendar

from school_management.utils import compute_attendance_percentage

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
CODES = {"Present": "P", "Absent": "A", "Late": "L", "Half Day": "H", "Leave": "LV"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	month = MONTHS.index(filters.month) + 1
	year = cint(filters.year)
	days = calendar.monthrange(year, month)[1]
	start, end = f"{year}-{month:02d}-01", f"{year}-{month:02d}-{days:02d}"
	cond, values = ["sa.docstatus = 1", "sa.attendance_date between %(start)s and %(end)s", "sa.academic_year = %(year)s",
		"sa.school_class = %(cls)s"], {"start": start, "end": end, "year": filters.academic_year, "cls": filters.school_class}
	if filters.division:
		cond.append("sa.division = %(div)s")
		values["div"] = filters.division
	rows = frappe.db.sql(f"""select ar.student, ar.student_name, ar.roll_number, sa.division, day(sa.attendance_date) as d,
		ar.attendance_status as s from `tabAttendance Row` ar join `tabStudent Attendance` sa on sa.name = ar.parent
		where {" and ".join(cond)}""", values, as_dict=True)
	students = {}
	for r in rows:
		st = students.setdefault(r.student, {"student": r.student, "student_name": r.student_name, "roll_number": r.roll_number,
			"division": r.division, "_counts": {}})
		key = f"d{r.d}"
		st[key] = (st.get(key) + "/" if st.get(key) else "") + CODES.get(r.s, r.s)
		st["_counts"][r.s] = st["_counts"].get(r.s, 0) + 1
	data = []
	for st in sorted(students.values(), key=lambda x: (x["division"] or "", cint(x["roll_number"]))):
		summary = compute_attendance_percentage(st.pop("_counts"))
		st.update({"present": summary.present + summary.late, "absent": summary.absent, "leave": summary.leave,
			"half_day": summary.half_day, "percentage": summary.percentage})
		data.append(st)
	columns = [
		{"label": _("Division"), "fieldname": "division", "width": 100},
		{"label": _("Roll"), "fieldname": "roll_number", "fieldtype": "Int", "width": 50},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 130},
		{"label": _("Name"), "fieldname": "student_name", "width": 160},
	] + [{"label": str(d), "fieldname": f"d{d}", "width": 38} for d in range(1, days + 1)] + [
		{"label": _("Present"), "fieldname": "present", "fieldtype": "Int", "width": 70},
		{"label": _("Absent"), "fieldname": "absent", "fieldtype": "Int", "width": 70},
		{"label": _("Leave"), "fieldname": "leave", "fieldtype": "Int", "width": 60},
		{"label": _("Half Day"), "fieldname": "half_day", "fieldtype": "Int", "width": 70},
		{"label": _("%"), "fieldname": "percentage", "fieldtype": "Percent", "width": 70},
	]
	return columns, data
