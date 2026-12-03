# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["sa.docstatus = 1", "sa.attendance_date = %(date)s"], {"date": filters.date}
	for key, col in (("school_class", "sa.school_class"), ("division", "sa.division"), ("session", "sa.session"),
			("status", "ar.attendance_status")):
		if filters.get(key):
			cond.append(f"{col} = %({key})s")
			values[key] = filters[key]
	data = frappe.db.sql(f"""select sa.school_class, sa.division, sa.session, ar.roll_number, ar.student, ar.student_name,
		ar.attendance_status, ar.remarks, sa.name as attendance
		from `tabAttendance Row` ar join `tabStudent Attendance` sa on sa.name = ar.parent
		where {" and ".join(cond)} order by sa.division, ar.roll_number""", values, as_dict=True)
	columns = [
		{"label": _("Class"), "fieldname": "school_class", "width": 100},
		{"label": _("Division"), "fieldname": "division", "width": 110},
		{"label": _("Session"), "fieldname": "session", "width": 90},
		{"label": _("Roll No."), "fieldname": "roll_number", "fieldtype": "Int", "width": 70},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 150},
		{"label": _("Name"), "fieldname": "student_name", "width": 180},
		{"label": _("Status"), "fieldname": "attendance_status", "width": 90},
		{"label": _("Remarks"), "fieldname": "remarks", "width": 160},
		{"label": _("Sheet"), "fieldname": "attendance", "fieldtype": "Link", "options": "Student Attendance", "width": 140},
	]
	counts = {}
	for d in data:
		counts[d.attendance_status] = counts.get(d.attendance_status, 0) + 1
	summary = [{"label": _(k), "value": v, "indicator": "green" if k == "Present" else "red" if k == "Absent" else "orange"}
		for k, v in counts.items()]
	return columns, data, None, None, summary
