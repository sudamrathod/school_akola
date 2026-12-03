# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SchoolClass(Document):
	def validate(self):
		if self.next_class == self.name:
			frappe.throw(_("Next Class cannot be the same class"))
		seen = set()
		for row in self.subjects:
			if row.subject in seen:
				frappe.throw(_("Row {0}: Subject {1} is repeated").format(row.idx, frappe.bold(row.subject)))
			seen.add(row.subject)
