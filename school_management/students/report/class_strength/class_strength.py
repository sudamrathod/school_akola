# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond = {"school_class": filters.school_class} if filters.school_class else {}
	divisions = frappe.get_all("Division", filters=cond, fields=["name", "school_class", "division_name", "capacity", "class_teacher_name"],
		order_by="school_class, division_name")
	counts = frappe.db.sql("""select division, gender, count(*) as c from `tabStudent Enrollment` e
		join `tabStudent` s on s.name = e.student where e.academic_year = %s and e.status = 'Active'
		group by division, gender""", filters.academic_year, as_dict=True)
	by = {}
	for c in counts:
		by.setdefault(c.division, {})[c.gender or "Other"] = c.c
	data = []
	for d in divisions:
		g = by.get(d.name, {})
		total = sum(g.values())
		data.append({"school_class": d.school_class, "division": d.name, "class_teacher": d.class_teacher_name,
			"boys": g.get("Male", 0), "girls": g.get("Female", 0), "other": g.get("Other", 0) + g.get("", 0),
			"enrolled": total, "capacity": d.capacity, "vacancy": cint(d.capacity) - total if d.capacity else None,
			"utilisation": flt(total * 100 / d.capacity, 1) if d.capacity else None})
	columns = [
		{"label": _("Class"), "fieldname": "school_class", "fieldtype": "Link", "options": "School Class", "width": 110},
		{"label": _("Division"), "fieldname": "division", "fieldtype": "Link", "options": "Division", "width": 120},
		{"label": _("Class Teacher"), "fieldname": "class_teacher", "width": 150},
		{"label": _("Boys"), "fieldname": "boys", "fieldtype": "Int", "width": 70},
		{"label": _("Girls"), "fieldname": "girls", "fieldtype": "Int", "width": 70},
		{"label": _("Other"), "fieldname": "other", "fieldtype": "Int", "width": 70},
		{"label": _("Enrolled"), "fieldname": "enrolled", "fieldtype": "Int", "width": 80},
		{"label": _("Capacity"), "fieldname": "capacity", "fieldtype": "Int", "width": 80},
		{"label": _("Vacancy"), "fieldname": "vacancy", "fieldtype": "Int", "width": 80},
		{"label": _("Utilisation %"), "fieldname": "utilisation", "fieldtype": "Percent", "width": 100},
	]
	chart = {"data": {"labels": [d["division"] for d in data], "datasets": [{"name": _("Enrolled"), "values": [d["enrolled"] for d in data]},
		{"name": _("Capacity"), "values": [cint(d["capacity"]) for d in data]}]}, "type": "bar"}
	return columns, data, None, chart
