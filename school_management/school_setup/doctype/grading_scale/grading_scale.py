# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class GradingScale(Document):
	def validate(self):
		if not self.grade_bands:
			frappe.throw(_("Add at least one Grade Band"))
		grades = set()
		bands = sorted(self.grade_bands, key=lambda b: flt(b.minimum_percentage))
		for b in self.grade_bands:
			if not 0 <= flt(b.minimum_percentage) <= flt(b.maximum_percentage) <= 100:
				frappe.throw(
					_("Row {0}: percentages must satisfy 0 <= minimum <= maximum <= 100").format(b.idx)
				)
			if b.grade in grades:
				frappe.throw(_("Row {0}: Grade {1} is repeated").format(b.idx, frappe.bold(b.grade)))
			grades.add(b.grade)
		for prev, cur in zip(bands, bands[1:]):
			if flt(cur.minimum_percentage) <= flt(prev.maximum_percentage):
				frappe.throw(
					_("Grade bands {0} and {1} overlap").format(frappe.bold(prev.grade), frappe.bold(cur.grade))
				)
			if flt(cur.minimum_percentage) - flt(prev.maximum_percentage) > 1:
				frappe.msgprint(
					_("There is a gap between grades {0} and {1}; marks in the gap use the lower grade.").format(
						prev.grade, cur.grade
					),
					indicator="orange",
				)
		if flt(bands[0].minimum_percentage) > 0 or flt(bands[-1].maximum_percentage) < 100:
			frappe.msgprint(_("Grade bands do not cover the full 0 - 100 range."), indicator="orange")
