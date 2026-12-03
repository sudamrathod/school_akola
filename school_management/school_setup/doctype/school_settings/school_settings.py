# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class SchoolSettings(Document):
	def validate(self):
		if cint(self.enable_accounting_integration):
			missing = [
				label
				for field, label in (
					("company", _("Company")),
					("receivable_account", _("Receivable Account")),
					("default_income_account", _("Default Income Account")),
				)
				if not self.get(field)
			]
			if missing:
				frappe.throw(_("Accounting integration needs: {0}").format(", ".join(missing)))
			if frappe.db.get_value("Account", self.receivable_account, "account_type") != "Receivable":
				frappe.throw(_("Receivable Account must be of type Receivable"))
		for field in ("attendance_backdate_days", "library_loan_days", "library_max_books_student"):
			if cint(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(field)))

	def on_update(self):
		frappe.clear_cache(doctype="School Settings")
