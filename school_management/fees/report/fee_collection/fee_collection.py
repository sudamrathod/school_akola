# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond, values = ["fp.docstatus = 1"], {}
	if filters.from_date:
		cond.append("fp.posting_date >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.to_date:
		cond.append("fp.posting_date <= %(to_date)s")
		values["to_date"] = filters.to_date
	for key, col in (("mode_of_payment", "fp.mode_of_payment"), ("student", "fp.student"), ("school_class", "fi.school_class")):
		if filters.get(key):
			cond.append(f"{col} = %({key})s")
			values[key] = filters[key]
	data = frappe.db.sql(f"""select fp.name as receipt, fp.posting_date, fp.student, fp.student_name, fi.school_class,
		pa.fee_invoice, pa.allocated_amount as amount, fp.mode_of_payment, fp.reference_no
		from `tabFee Payment` fp left join `tabPayment Allocation` pa on pa.parent = fp.name
		left join `tabFee Invoice` fi on fi.name = pa.fee_invoice
		where {" and ".join(cond)} order by fp.posting_date, fp.name""", values, as_dict=True)
	unalloc = frappe.db.sql(f"""select fp.name as receipt, fp.posting_date, fp.student, fp.student_name, null as school_class,
		null as fee_invoice, fp.unallocated_amount as amount, fp.mode_of_payment, fp.reference_no
		from `tabFee Payment` fp where fp.unallocated_amount > 0 and {" and ".join(c for c in cond if not c.startswith("fi."))}""",
		values, as_dict=True) if not filters.school_class else []
	data = [d for d in data if d.fee_invoice] + unalloc
	columns = [
		{"label": _("Receipt"), "fieldname": "receipt", "fieldtype": "Link", "options": "Fee Payment", "width": 150},
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Student"), "fieldname": "student", "fieldtype": "Link", "options": "Student", "width": 140},
		{"label": _("Name"), "fieldname": "student_name", "width": 170},
		{"label": _("Class"), "fieldname": "school_class", "width": 90},
		{"label": _("Invoice"), "fieldname": "fee_invoice", "fieldtype": "Link", "options": "Fee Invoice", "width": 150},
		{"label": _("Amount"), "fieldname": "amount", "fieldtype": "Currency", "width": 120},
		{"label": _("Mode"), "fieldname": "mode_of_payment", "width": 110},
		{"label": _("Reference"), "fieldname": "reference_no", "width": 130},
	]
	by_mode = {}
	for d in data:
		by_mode[d.mode_of_payment] = by_mode.get(d.mode_of_payment, 0) + flt(d.amount)
	summary = [{"label": _("Total Collected"), "value": sum(by_mode.values()), "datatype": "Currency", "indicator": "green"}] + [
		{"label": k, "value": v, "datatype": "Currency", "indicator": "blue"} for k, v in by_mode.items()]
	return columns, data, None, None, summary
