# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time


class AttendanceSession(Document):
	def validate(self):
		if self.start_time and self.end_time and get_time(self.start_time) >= get_time(self.end_time):
			frappe.throw(_("Start Time must be before End Time"))
