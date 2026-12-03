# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["ct.docstatus = 1", "ct.academic_year = %(year)s",
		"ct.effective_from <= curdate()", "ifnull(ct.effective_to, '9999-12-31') >= curdate()"], {"year": filters.academic_year}
	if filters.teacher:
		cond.append("ts.teacher = %(teacher)s")
		values["teacher"] = filters.teacher
	if filters.school_class:
		cond.append("ct.school_class = %(cls)s")
		values["cls"] = filters.school_class
	data = frappe.db.sql(f"""select ts.teacher, ts.teacher_name, ct.school_class, ct.division, ts.subject, count(*) as periods
		from `tabTimetable Slot` ts join `tabClass Timetable` ct on ct.name = ts.parent
		where {" and ".join(cond)} group by ts.teacher, ts.teacher_name, ct.school_class, ct.division, ts.subject
		order by ts.teacher_name, ct.school_class""", values, as_dict=True)
	alloc = frappe.get_all("Teacher Allocation", filters={"academic_year": filters.academic_year},
		fields=["teacher", "school_class", "division", "subject", "weekly_periods"])
	planned = {(a.teacher, a.school_class, a.division, a.subject): a.weekly_periods for a in alloc}
	totals = {}
	for d in data:
		d.planned = planned.get((d.teacher, d.school_class, d.division, d.subject)) or planned.get((d.teacher, d.school_class, None, d.subject))
		totals[d.teacher] = totals.get(d.teacher, 0) + d.periods
	for d in data:
		d.total_periods = totals[d.teacher]
	columns = [
		{"label": _("Teacher"), "fieldname": "teacher", "fieldtype": "Link", "options": "Teacher", "width": 110},
		{"label": _("Name"), "fieldname": "teacher_name", "width": 160},
		{"label": _("Class"), "fieldname": "school_class", "width": 90},
		{"label": _("Division"), "fieldname": "division", "width": 100},
		{"label": _("Subject"), "fieldname": "subject", "width": 130},
		{"label": _("Periods / Week"), "fieldname": "periods", "fieldtype": "Int", "width": 110},
		{"label": _("Planned"), "fieldname": "planned", "fieldtype": "Int", "width": 80},
		{"label": _("Teacher Total / Week"), "fieldname": "total_periods", "fieldtype": "Int", "width": 140},
	]
	return columns, data
