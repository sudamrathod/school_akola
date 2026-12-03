# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class FeeStructure(Document):
	def validate(self):
		seen = set()
		for item in self.items:
			if flt(item.amount) <= 0:
				frappe.throw(_("Row {0}: Amount must be greater than zero").format(item.idx))
			if item.fee_category in seen:
				frappe.throw(_("Row {0}: Fee Category {1} is repeated").format(item.idx, item.fee_category))
			seen.add(item.fee_category)
		self.total_amount = sum(flt(i.amount) for i in self.items)
		if self.instalments:
			total_pct = sum(flt(i.percentage) for i in self.instalments)
			if abs(total_pct - 100) > 0.001:
				frappe.throw(_("Instalment percentages must add up to 100 (currently {0})").format(total_pct))
			names = [i.instalment_name for i in self.instalments]
			if len(names) != len(set(names)):
				frappe.throw(_("Instalment names must be unique"))
			start, end = frappe.db.get_value("Academic Year", self.academic_year, ["start_date", "end_date"])
			for i in self.instalments:
				if not getdate(start) <= getdate(i.due_date) <= getdate(end):
					frappe.msgprint(_("Instalment {0} due date is outside the academic year").format(i.instalment_name), indicator="orange")
		if not self.school:
			self.school = frappe.db.get_value("Academic Year", self.academic_year, "school")

	def get_instalment(self, instalment_name):
		for i in self.instalments:
			if i.instalment_name == instalment_name:
				return i
		return None
