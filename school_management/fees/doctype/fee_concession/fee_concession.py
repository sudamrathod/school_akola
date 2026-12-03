# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class FeeConcession(Document):
	def validate(self):
		if flt(self.value) <= 0:
			frappe.throw(_("Value must be greater than zero"))
		if self.discount_type == "Percentage" and flt(self.value) > 100:
			frappe.throw(_("Percentage cannot exceed 100"))
		dup = frappe.db.exists("Fee Concession", {
			"student": self.student, "academic_year": self.academic_year, "fee_category": self.fee_category or ("is", "not set"),
			"docstatus": 1, "name": ("!=", self.name),
		})
		if dup:
			frappe.throw(_("An approved concession already exists for this student / category: {0}").format(dup))
