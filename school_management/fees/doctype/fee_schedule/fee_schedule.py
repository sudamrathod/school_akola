# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from school_management.fees.doctype.fee_invoice.fee_invoice import make_invoice
from school_management.utils import get_enrolled_students, validate_division_class


class FeeSchedule(Document):
	def validate(self):
		validate_division_class(self.division, self.school_class)
		fs = frappe.get_doc("Fee Structure", self.fee_structure)
		if fs.docstatus != 1:
			frappe.throw(_("Fee Structure must be submitted"))
		if fs.academic_year != self.academic_year or fs.school_class != self.school_class:
			frappe.throw(_("Fee Structure does not match the academic year / class"))
		if fs.instalments and not self.instalment:
			frappe.throw(_("Select the instalment to bill"))
		if self.instalment and not fs.get_instalment(self.instalment):
			frappe.throw(_("Instalment {0} not found in {1}").format(self.instalment, self.fee_structure))
		if self.docstatus == 0:
			self.generation_status = "Pending"

	def on_submit(self):
		students = get_enrolled_students(self.academic_year, self.school_class, self.division)
		if not students:
			frappe.throw(_("No active enrollments found"))
		self.db_set("generation_status", "In Process")
		if len(students) > 50:
			frappe.enqueue(generate_invoices, fee_schedule=self.name, queue="long", timeout=3000, enqueue_after_commit=True)
			frappe.msgprint(_("Invoice generation queued for {0} students").format(len(students)), alert=True)
		else:
			generate_invoices(self.name)


def generate_invoices(fee_schedule):
	"""Idempotent: skips enrollments already billed for this structure + instalment."""
	sched = frappe.get_doc("Fee Schedule", fee_schedule)
	created, errors = 0, []
	for s in get_enrolled_students(sched.academic_year, sched.school_class, sched.division):
		exists = frappe.db.exists("Fee Invoice", {
			"enrollment": s.enrollment, "fee_structure": sched.fee_structure,
			"instalment": sched.instalment or ("is", "not set"), "docstatus": ("<", 2), "late_fee_for": ("is", "not set"),
		})
		if exists:
			continue
		try:
			inv = make_invoice(s.enrollment, sched.fee_structure, sched.instalment or None, sched.posting_date,
				sched.due_date, fee_schedule=sched.name)
			inv.flags.ignore_permissions = True
			inv.insert()
			if cint(sched.submit_invoices):
				inv.submit()
			created += 1
		except Exception as e:
			errors.append(f"{s.student_name}: {e}")
			frappe.log_error(title=f"Fee Schedule {fee_schedule}: {s.student}")
	sched.db_set({
		"invoices_created": cint(sched.invoices_created) + created,
		"generation_status": "Failed" if errors and not created else "Completed",
		"error_log": "\n".join(errors)[:5000] if errors else None,
	})
	return created
