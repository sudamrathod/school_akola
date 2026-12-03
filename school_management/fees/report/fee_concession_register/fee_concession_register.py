# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {}
	if filters.academic_year:
		f["academic_year"] = filters.academic_year
	if filters.from_date and filters.to_date:
		f["creation"] = ("between", [filters.from_date, f"{filters.to_date} 23:59:59"])
	if filters.approval_status:
		f["docstatus"] = {"Draft": 0, "Approved": 1, "Cancelled": 2}[filters.approval_status]
	data = frappe.get_all("Fee Concession", filters=f, fields=["name", "student", "student_name", "academic_year",
		"concession_type", "fee_category", "discount_type", "value", "docstatus", "reason"], order_by="creation desc")
	for d in data:
		d.approval_status = {0: _("Draft"), 1: _("Approved"), 2: _("Cancelled")}[d.docstatus]
		d.discount_given = frappe.db.sql("""select ifnull(sum(fii.discount), 0) from `tabFee Invoice Item` fii
			join `tabFee Invoice` fi on fi.name = fii.parent where fi.docstatus = 1 and fi.student = %s and fi.academic_year = %s
			and (%s = '' or fii.fee_category = %s)""", (d.student, d.academic_year, d.fee_category or "", d.fee_category or ""))[0][0]
	columns = [
		{"label": _("Concession"), "fieldname": "name", "fieldtype": "Link", "options": "Fee Concession", "width": 140},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 140},
		{"label": _("Name"), "fieldname": "student_name", "width": 160},
		{"label": _("Type"), "fieldname": "concession_type", "width": 110},
		{"label": _("Fee Category"), "fieldname": "fee_category", "width": 120},
		{"label": _("Discount"), "fieldname": "discount_type", "width": 90},
		{"label": _("Value"), "fieldname": "value", "fieldtype": "Float", "width": 80},
		{"label": _("Discount Given"), "fieldname": "discount_given", "fieldtype": "Currency", "width": 120},
		{"label": _("Approval"), "fieldname": "approval_status", "width": 90},
		{"label": _("Reason"), "fieldname": "reason", "width": 200},
	]
	return columns, data
