# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class Division(Document):
	def validate(self):
		if cint(self.capacity) < 0:
			frappe.throw(_("Capacity cannot be negative"))
