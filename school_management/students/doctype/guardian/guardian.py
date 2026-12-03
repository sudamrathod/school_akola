# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import cint, now_datetime


class Guardian(Document):
	def validate(self):
		previous = self.get_doc_before_save()
		was_verified = cint(previous.is_verified) if previous else 0
		if cint(self.is_verified) and not was_verified:
			self.verified_by = frappe.session.user
			self.verified_on = now_datetime()
		elif not cint(self.is_verified):
			self.verified_by = None
			self.verified_on = None

	def on_update(self):
		if self.user and cint(self.is_verified):
			user = frappe.get_doc("User", self.user)
			if "Guardian" not in [r.role for r in user.roles]:
				user.flags.ignore_permissions = True
				user.add_roles("Guardian")
