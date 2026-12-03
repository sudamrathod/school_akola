# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["ta.docstatus = 1"], {}
	for key, col in (("route", "ta.route"), ("vehicle", "tr.vehicle"), ("school_class", "e.school_class"), ("status", "ta.status")):
		if filters.get(key):
			cond.append(f"{col} = %({key})s")
			values[key] = filters[key]
	data = frappe.db.sql(f"""select ta.route, tr.vehicle, ta.stop, ta.pickup_time, ta.drop_time, ta.student, ta.student_name,
		e.school_class, e.division, ta.start_date, ta.end_date, ta.status,
		(select g.mobile_number from `tabStudent Guardian` sg join `tabGuardian` g on g.name = sg.guardian
			where sg.parent = ta.student order by sg.is_primary desc limit 1) as guardian_phone
		from `tabTransport Assignment` ta join `tabTransport Route` tr on tr.name = ta.route
		left join `tabStudent Enrollment` e on e.name = ta.enrollment
		where {" and ".join(cond)} order by ta.route, ta.pickup_time""", values, as_dict=True)
	columns = [
		{"label": _("Route"), "fieldname": "route", "fieldtype": "Link", "options": "Transport Route", "width": 130},
		{"label": _("Vehicle"), "fieldname": "vehicle", "width": 110},
		{"label": _("Stop"), "fieldname": "stop", "width": 130},
		{"label": _("Pickup"), "fieldname": "pickup_time", "fieldtype": "Time", "width": 80},
		{"label": _("Drop"), "fieldname": "drop_time", "fieldtype": "Time", "width": 80},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 130},
		{"label": _("Name"), "fieldname": "student_name", "width": 160},
		{"label": _("Class"), "fieldname": "school_class", "width": 80},
		{"label": _("Division"), "fieldname": "division", "width": 90},
		{"label": _("Guardian Phone"), "fieldname": "guardian_phone", "width": 120},
		{"label": _("From"), "fieldname": "start_date", "fieldtype": "Date", "width": 95},
		{"label": _("To"), "fieldname": "end_date", "fieldtype": "Date", "width": 95},
		{"label": _("Status"), "fieldname": "status", "width": 70},
	]
	return columns, data
