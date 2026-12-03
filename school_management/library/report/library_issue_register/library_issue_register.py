# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["bi.docstatus = 1"], {}
	if filters.from_date:
		cond.append("bi.issue_date >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.to_date:
		cond.append("bi.issue_date <= %(to_date)s")
		values["to_date"] = filters.to_date
	for key, col in (("member", "bi.member"), ("book", "bi.book"), ("status", "bi.status")):
		if filters.get(key):
			cond.append(f"{col} = %({key})s")
			values[key] = filters[key]
	if filters.overdue_only:
		cond.append("bi.status = 'Issued' and bi.due_date < curdate()")
	data = frappe.db.sql(f"""select bi.name, bi.book_title, bi.book_copy, bi.member_type, bi.member, bi.member_name,
		bi.issue_date, bi.due_date, bi.return_date, bi.status, br.fine_amount, br.condition,
		case when bi.status = 'Issued' and bi.due_date < curdate() then datediff(curdate(), bi.due_date) else br.days_overdue end as days_overdue
		from `tabBook Issue` bi left join `tabBook Return` br on br.book_issue = bi.name and br.docstatus = 1
		where {" and ".join(cond)} order by bi.issue_date desc""", values, as_dict=True)
	columns = [
		{"label": _("Issue"), "fieldname": "name", "fieldtype": "Link", "options": "Book Issue", "width": 130},
		{"label": _("Book"), "fieldname": "book_title", "width": 180},
		{"label": _("Copy"), "fieldname": "book_copy", "width": 100},
		{"label": _("Member"), "fieldname": "member_name", "width": 160},
		{"label": _("Type"), "fieldname": "member_type", "width": 80},
		{"label": _("Issued"), "fieldname": "issue_date", "fieldtype": "Date", "width": 100},
		{"label": _("Due"), "fieldname": "due_date", "fieldtype": "Date", "width": 100},
		{"label": _("Returned"), "fieldname": "return_date", "fieldtype": "Date", "width": 100},
		{"label": _("Status"), "fieldname": "status", "width": 80},
		{"label": _("Days Overdue"), "fieldname": "days_overdue", "fieldtype": "Int", "width": 100},
		{"label": _("Condition"), "fieldname": "condition", "width": 90},
		{"label": _("Fine"), "fieldname": "fine_amount", "fieldtype": "Currency", "width": 90},
	]
	return columns, data
