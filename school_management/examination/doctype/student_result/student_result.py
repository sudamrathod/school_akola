# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class StudentResult(Document):
	def validate(self):
		if self.flags.from_exam:
			return
		previous = self.get_doc_before_save()
		if previous and previous.publication_status == "Published":
			frappe.throw(_("Published results are locked. Amend the Student Assessment to correct marks."),
				title=_("Result Locked"))
		if previous:
			protected = ("total_obtained_marks", "total_maximum_marks", "percentage", "grade", "result_status", "rank",
				"publication_status")
			for f in protected:
				if previous.get(f) != self.get(f):
					frappe.throw(_("{0} is calculated by the system and cannot be edited").format(self.meta.get_label(f)))

	def on_trash(self):
		if self.publication_status == "Published":
			frappe.throw(_("Published results cannot be deleted"))
