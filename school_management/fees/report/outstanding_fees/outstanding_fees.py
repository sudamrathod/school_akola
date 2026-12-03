# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {"docstatus": 1, "outstanding_amount": (">", 0)}
	for key in ("academic_year", "school_class", "student"):
		if filters.get(key):
			f[key] = filters[key]
	if filters.due_date:
		f["due_date"] = ("<=", filters.due_date)
	data = frappe.get_all("Fee Invoice", filters=f, order_by="due_date",
		fields=["student", "student_name", "school_class", "name as invoice", "instalment", "due_date", "grand_total",
			"paid_amount", "write_off_amount", "outstanding_amount", "status"])
	today = getdate()
	for d in data:
		d.days_overdue = max(0, (today - getdate(d.due_date)).days)
	columns = [
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 140},
		{"label": _("Name"), "fieldname": "student_name", "width": 170},
		{"label": _("Class"), "fieldname": "school_class", "width": 90},
		{"label": _("Invoice"), "fieldname": "invoice", "fieldtype": "Link", "options": "Fee Invoice", "width": 150},
		{"label": _("Instalment"), "fieldname": "instalment", "width": 100},
		{"label": _("Due Date"), "fieldname": "due_date", "fieldtype": "Date", "width": 100},
		{"label": _("Total"), "fieldname": "grand_total", "fieldtype": "Currency", "width": 110},
		{"label": _("Paid"), "fieldname": "paid_amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Written Off"), "fieldname": "write_off_amount", "fieldtype": "Currency", "width": 100},
		{"label": _("Balance"), "fieldname": "outstanding_amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Days Overdue"), "fieldname": "days_overdue", "fieldtype": "Int", "width": 100},
		{"label": _("Status"), "fieldname": "status", "width": 90},
	]
	summary = [{"label": _("Total Outstanding"), "value": sum(flt(d.outstanding_amount) for d in data), "datatype": "Currency", "indicator": "red"},
		{"label": _("Invoices"), "value": len(data), "datatype": "Int", "indicator": "blue"}]
	return columns, data, None, None, summary
