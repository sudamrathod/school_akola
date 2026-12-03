# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Teacher(Document):
	def validate(self):
		self.teacher_name = " ".join(filter(None, [self.first_name, self.last_name]))
		if self.employee and frappe.db.exists("DocType", "Employee"):
			dup = frappe.db.get_value("Teacher", {"employee": self.employee, "name": ("!=", self.name)})
			if dup:
				frappe.throw(_("Employee {0} is already linked to Teacher {1}").format(self.employee, dup))

	def on_update(self):
		if self.user_id and self.status == "Active":
			user = frappe.get_doc("User", self.user_id)
			if "Teacher" not in [r.role for r in user.roles]:
				user.flags.ignore_permissions = True
				user.add_roles("Teacher")
