# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Daily scheduled jobs (see hooks.scheduler_events)."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, getdate, nowdate

from school_management.fees.doctype.fee_invoice.fee_invoice import update_invoice_status
from school_management.utils import get_settings, notify_guardians, safe_sendmail


def update_overdue_invoices():
	"""Mark overdue invoices and (optionally) raise one late-fee invoice per overdue invoice."""
	settings = get_settings()
	today = getdate(nowdate())
	overdue = frappe.get_all(
		"Fee Invoice",
		filters={"docstatus": 1, "outstanding_amount": (">", 0), "due_date": ("<", today), "status": ("!=", "Overdue")},
		pluck="name",
	)
	for name in overdue:
		update_invoice_status(name)
	if not (flt(settings.late_fee_amount) and settings.late_fee_category):
		return
	for inv in frappe.get_all(
		"Fee Invoice",
		filters={"docstatus": 1, "status": "Overdue", "late_fee_for": ("is", "not set")},
		fields=["name", "student", "enrollment"],
	):
		if frappe.db.exists("Fee Invoice", {"late_fee_for": inv.name, "docstatus": ("<", 2)}):
			continue
		try:
			late = frappe.get_doc({
				"doctype": "Fee Invoice", "student": inv.student, "enrollment": inv.enrollment,
				"posting_date": today, "due_date": add_days(today, 7), "late_fee_for": inv.name,
				"remarks": _("Late fee for overdue invoice {0}").format(inv.name),
				"items": [{"fee_category": settings.late_fee_category, "description": _("Late fee"),
					"amount": settings.late_fee_amount}],
			})
			late.flags.ignore_permissions = True
			late.insert()
			late.submit()
		except Exception:
			frappe.log_error(title=f"Late fee failed for {inv.name}")
	frappe.db.commit()


def send_fee_reminders():
	settings = get_settings()
	today = getdate(nowdate())
	days = cint(settings.fee_due_reminder_days)
	if days:
		for inv in frappe.get_all(
			"Fee Invoice",
			filters={"docstatus": 1, "outstanding_amount": (">", 0), "due_date": add_days(today, days)},
			fields=["name", "student", "student_name", "due_date", "outstanding_amount"],
		):
			notify_guardians(
				inv.student,
				_("Fee due on {0}: {1}").format(frappe.format(inv.due_date, "Date"), inv.student_name),
				_("Dear Parent,<br><br>Invoice <b>{0}</b> for {1} with an outstanding balance of <b>{2}</b> is due on {3}.").format(
					inv.name, inv.student_name, frappe.format(inv.outstanding_amount, "Currency"), frappe.format(inv.due_date, "Date")),
				"Fee Invoice", inv.name)
	freq = cint(settings.overdue_reminder_frequency)
	if freq:
		accountants = [u for u in frappe.get_all("Has Role", filters={"role": "School Accountant", "parenttype": "User"},
			pluck="parent") if frappe.db.get_value("User", u, "enabled")]
		lines = []
		for inv in frappe.get_all(
			"Fee Invoice",
			filters={"docstatus": 1, "status": "Overdue", "outstanding_amount": (">", 0)},
			fields=["name", "student", "student_name", "due_date", "outstanding_amount"],
		):
			overdue_days = date_diff(today, inv.due_date)
			if overdue_days > 0 and overdue_days % freq == 0:
				notify_guardians(
					inv.student,
					_("Overdue fee reminder: {0}").format(inv.student_name),
					_("Dear Parent,<br><br>Invoice <b>{0}</b> was due on {1} and <b>{2}</b> is still outstanding ({3} days overdue).").format(
						inv.name, frappe.format(inv.due_date, "Date"), frappe.format(inv.outstanding_amount, "Currency"), overdue_days),
					"Fee Invoice", inv.name)
				lines.append(f"<tr><td>{inv.name}</td><td>{inv.student_name}</td><td>{overdue_days}</td><td>{frappe.format(inv.outstanding_amount, 'Currency')}</td></tr>")
		if lines and accountants:
			safe_sendmail(recipients=accountants, subject=_("Overdue fee reminders sent ({0})").format(len(lines)),
				message="<table border='1' cellpadding='4'><tr><th>Invoice</th><th>Student</th><th>Days</th><th>Outstanding</th></tr>"
				+ "".join(lines) + "</table>")


def send_library_reminders():
	settings = get_settings()
	days = cint(settings.library_due_reminder_days)
	today = getdate(nowdate())
	issues = frappe.get_all(
		"Book Issue",
		filters={"docstatus": 1, "status": "Issued", "member_type": "Student",
			"due_date": ("in", [add_days(today, days), add_days(today, -1)])},
		fields=["name", "member", "member_name", "book_title", "due_date"],
	)
	for i in issues:
		overdue = getdate(i.due_date) < today
		notify_guardians(
			i.member,
			_("Library book {0}: {1}").format(_("overdue") if overdue else _("due soon"), i.book_title),
			_("The library book <b>{0}</b> issued to {1} {2} on {3}. Please return it to avoid a fine.").format(
				i.book_title, i.member_name, _("was due") if overdue else _("is due"), frappe.format(i.due_date, "Date")),
			"Book Issue", i.name)


def send_vehicle_compliance_reminders():
	days = cint(get_settings().vehicle_compliance_reminder_days)
	if not days:
		return
	limit = add_days(nowdate(), days)
	fields = ["insurance_expiry", "fitness_expiry", "permit_expiry", "pollution_certificate_expiry"]
	rows = []
	for v in frappe.get_all("School Vehicle", filters={"status": ("!=", "Inactive")}, fields=["name"] + fields):
		for f in fields:
			if v.get(f) and getdate(v.get(f)) <= getdate(limit):
				rows.append(f"<li>{v.name}: {frappe.unscrub(f)} on {frappe.format(v.get(f), 'Date')}</li>")
	users = frappe.get_all("Has Role", filters={"role": "Transport Manager", "parenttype": "User"}, pluck="parent")
	emails = [u for u in users if frappe.db.get_value("User", u, "enabled")]
	if rows and emails:
		safe_sendmail(recipients=emails, subject=_("Vehicle compliance documents expiring"), message="<ul>" + "".join(rows) + "</ul>")

