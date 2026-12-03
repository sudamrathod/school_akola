# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Optional ERPNext accounting integration.

When *School Settings > Enable Accounting Integration* is on, every submitted fee
transaction posts a Journal Entry (and cancels it on cancellation):

=============  ===============================  ===============================
Document       Debit                            Credit
=============  ===============================  ===============================
Fee Invoice    Receivable (party = Customer)    Income account per fee category
Fee Payment    Mode of Payment account          Receivable (party = Customer)
Fee Refund     Receivable (party = Customer)    Mode of Payment account
Fee Write Off  Write-off account                Receivable (party = Customer)
=============  ===============================  ===============================
"""

import frappe
from frappe import _
from frappe.utils import cint, flt


def is_enabled():
	return cint(frappe.get_cached_doc("School Settings").enable_accounting_integration) and frappe.db.exists(
		"DocType", "Journal Entry"
	)


def _settings():
	return frappe.get_cached_doc("School Settings")


def ensure_customer(student):
	"""Create an ERPNext Customer for the student (idempotent)."""
	if not is_enabled() or student.customer:
		return student.customer
	settings = _settings()
	group = settings.customer_group or frappe.db.get_single_value("Selling Settings", "customer_group")
	if not group:
		group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": f"{student.student_name} ({student.name})",
			"customer_type": "Individual",
			"customer_group": group,
			"territory": frappe.db.get_single_value("Selling Settings", "territory")
			or frappe.db.get_value("Territory", {"is_group": 0}, "name"),
		}
	)
	customer.flags.ignore_permissions = True
	customer.insert()
	student.db_set("customer", customer.name)
	return customer.name


def _customer_for(student_name):
	student = frappe.get_doc("Student", student_name)
	return ensure_customer(student)


def _cost_center():
	settings = _settings()
	return settings.cost_center or frappe.get_cached_value("Company", settings.company, "cost_center")


def _mode_of_payment_account(mode_of_payment):
	settings = _settings()
	account = frappe.db.get_value(
		"Mode of Payment Account", {"parent": mode_of_payment, "company": settings.company}, "default_account"
	)
	if not account:
		frappe.throw(
			_("Set the default account for Mode of Payment {0} and company {1}").format(
				frappe.bold(mode_of_payment), settings.company
			)
		)
	return account


def _make_je(doc, posting_date, rows, remark):
	settings = _settings()
	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = settings.company
	je.posting_date = posting_date
	je.user_remark = remark
	je.cheque_no = doc.get("reference_no") or doc.name
	je.cheque_date = posting_date
	for r in rows:
		r.setdefault("cost_center", _cost_center())
		r["debit_in_account_currency"] = flt(r.pop("debit", 0))
		r["credit_in_account_currency"] = flt(r.pop("credit", 0))
		je.append("accounts", r)
	je.flags.ignore_permissions = True
	je.insert()
	je.submit()
	doc.db_set("journal_entry", je.name)
	return je.name


def cancel_je(doc):
	if doc.get("journal_entry") and frappe.db.get_value("Journal Entry", doc.journal_entry, "docstatus") == 1:
		je = frappe.get_doc("Journal Entry", doc.journal_entry)
		je.flags.ignore_permissions = True
		je.cancel()


def post_invoice(inv):
	if not is_enabled() or not flt(inv.grand_total):
		return
	settings = _settings()
	customer = _customer_for(inv.student)
	rows = [
		{
			"account": settings.receivable_account,
			"party_type": "Customer",
			"party": customer,
			"debit": inv.grand_total,
		}
	]
	income = {}
	for item in inv.items:
		account = frappe.get_cached_value("Fee Category", item.fee_category, "income_account") or settings.default_income_account
		income[account] = income.get(account, 0) + flt(item.net_amount)
	for account, amount in income.items():
		if amount:
			rows.append({"account": account, "credit": amount})
	_make_je(inv, inv.posting_date, rows, _("Fee Invoice {0} for {1}").format(inv.name, inv.student_name))


def post_payment(pay):
	if not is_enabled():
		return
	settings = _settings()
	customer = _customer_for(pay.student)
	_make_je(
		pay,
		pay.posting_date,
		[
			{"account": _mode_of_payment_account(pay.mode_of_payment), "debit": pay.paid_amount},
			{"account": settings.receivable_account, "party_type": "Customer", "party": customer, "credit": pay.paid_amount},
		],
		_("Fee Receipt {0} from {1}").format(pay.name, pay.student_name),
	)


def post_refund(ref):
	if not is_enabled():
		return
	settings = _settings()
	customer = _customer_for(ref.student)
	_make_je(
		ref,
		ref.refund_date,
		[
			{"account": settings.receivable_account, "party_type": "Customer", "party": customer, "debit": ref.refund_amount},
			{"account": _mode_of_payment_account(ref.mode_of_payment), "credit": ref.refund_amount},
		],
		_("Fee Refund {0} to {1}: {2}").format(ref.name, ref.student_name, ref.reason),
	)


def post_write_off(wo):
	if not is_enabled():
		return
	settings = _settings()
	if not settings.write_off_account:
		frappe.throw(_("Set Write Off Account in School Settings"))
	customer = _customer_for(wo.student)
	_make_je(
		wo,
		wo.posting_date,
		[
			{"account": settings.write_off_account, "debit": wo.amount},
			{"account": settings.receivable_account, "party_type": "Customer", "party": customer, "credit": wo.amount},
		],
		_("Fee Write Off {0} on {1}: {2}").format(wo.name, wo.fee_invoice, wo.reason),
	)
