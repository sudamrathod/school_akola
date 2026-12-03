# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, nowdate, today

from school_management.utils import validate_division_class

DECISION_STATES = ("Approved", "Rejected", "Waitlisted")
POST_SUBMIT_STATES = ("Submitted", "Under Review", "Approved", "Waitlisted", "Enrolled")


class StudentAdmission(Document):
	def validate(self):
		self.applicant_name = " ".join(filter(None, [self.first_name, self.middle_name, self.last_name]))
		if self.date_of_birth and getdate(self.date_of_birth) >= getdate(nowdate()):
			frappe.throw(_("Date of Birth must be in the past"))
		self.validate_guardians()
		self.set_document_verifier()
		previous = self.get_doc_before_save()
		self._status_changed = not previous or previous.status != self.status
		if self.status in POST_SUBMIT_STATES:
			self.validate_duplicate_application()
		if self._status_changed and self.status == "Approved":
			self.validate_documents()
			self.validate_duplicate_student()
		if self._status_changed and self.status in DECISION_STATES:
			self.decision_by = frappe.session.user
			self.decision_date = today()
		if self.status == "Enrolled":
			if not self.division:
				frappe.throw(_("Select the Division before enrolling the applicant"))
			validate_division_class(self.division, self.applying_for_class)
		if previous and previous.status == "Enrolled" and self.status != "Enrolled":
			frappe.throw(_("An enrolled application cannot be moved back"))

	def on_update(self):
		if self.status == "Enrolled" and not self.student_enrollment:
			self.enroll()

	def on_trash(self):
		if self.student_enrollment:
			frappe.throw(_("Enrolled applications cannot be deleted"))

	# ------------------------------------------------------------ validations
	def validate_guardians(self):
		if not self.guardians:
			frappe.throw(_("Add at least one guardian"))
		primaries = [g for g in self.guardians if cint(g.is_primary)]
		if not primaries:
			self.guardians[0].is_primary = 1
		elif len(primaries) > 1:
			frappe.throw(_("Only one guardian can be marked as primary"))

	def set_document_verifier(self):
		for d in self.documents:
			if cint(d.verified) and not d.verified_by:
				d.verified_by = frappe.session.user
			elif not cint(d.verified):
				d.verified_by = None

	def validate_documents(self):
		mandatory = frappe.get_all("School Document Type", filters={"mandatory_for_admission": 1}, pluck="name")
		provided = {d.document_type for d in self.documents if d.attachment and cint(d.verified)}
		missing = [m for m in mandatory if m not in provided]
		if missing:
			frappe.throw(
				_("The following mandatory documents must be uploaded and verified before approval: {0}").format(
					", ".join(frappe.bold(m) for m in missing)
				),
				title=_("Documents Pending"),
			)

	def validate_duplicate_application(self):
		dup = frappe.db.sql(
			"""select name from `tabStudent Admission`
			where name != %(name)s and lower(first_name) = lower(%(first)s)
			and lower(ifnull(last_name, '')) = lower(%(last)s) and date_of_birth = %(dob)s
			and academic_year = %(year)s and status not in ('Draft', 'Rejected') limit 1""",
			{"name": self.name or "", "first": self.first_name, "last": self.last_name or "",
				"dob": self.date_of_birth, "year": self.academic_year},
		)
		if dup:
			frappe.throw(
				_("A similar application already exists for this academic year: {0}").format(
					frappe.get_desk_link("Student Admission", dup[0][0])
				),
				title=_("Duplicate Application"),
			)

	def validate_duplicate_student(self):
		if self.existing_student or cint(self.ignore_duplicate_check):
			return
		matches = find_duplicate_students(self.first_name, self.last_name, self.date_of_birth)
		if matches:
			frappe.throw(
				_(
					"Possible existing student(s) found: {0}. Either link the record in <b>Existing Student</b> "
					"or tick <b>Ignore Duplicate Check</b>."
				).format(", ".join(frappe.get_desk_link("Student", m) for m in matches)),
				title=_("Possible Duplicate Student"),
			)

	# ------------------------------------------------------------ enrollment
	def enroll(self):
		"""Create/link Student + Guardians and create the first Student Enrollment."""
		student = self.existing_student or self.create_student()
		active = frappe.db.get_value(
			"Student Enrollment", {"student": student, "academic_year": self.academic_year, "status": "Active"}
		)
		if active:
			enrollment = active
		else:
			enr = frappe.get_doc(
				{
					"doctype": "Student Enrollment",
					"student": student,
					"academic_year": self.academic_year,
					"school_class": self.applying_for_class,
					"division": self.division,
					"roll_number": self.roll_number,
					"enrollment_date": today(),
					"status": "Active",
					"fee_structure": self.fee_structure,
					"school": self.school,
					"student_admission": self.name,
				}
			)
			enr.flags.ignore_permissions = True
			enr.insert()
			enrollment = enr.name
		self.db_set({"student": student, "student_enrollment": enrollment}, notify=True)
		frappe.msgprint(
			_("Student {0} enrolled ({1})").format(
				frappe.get_desk_link("Student", student), frappe.get_desk_link("Student Enrollment", enrollment)
			),
			indicator="green",
			alert=True,
		)

	def create_student(self):
		guardians = []
		for g in self.guardians:
			guardian = frappe.db.get_value("Guardian", {"mobile_number": g.phone, "guardian_name": g.guardian_name})
			if not guardian:
				gdoc = frappe.get_doc(
					{
						"doctype": "Guardian",
						"guardian_name": g.guardian_name,
						"mobile_number": g.phone,
						"email": g.email,
						"occupation": g.occupation,
						"address": self.current_address,
						# portal account created during online registration; access still needs verification
						"user": g.email if g.email and frappe.db.exists("User", g.email) and not frappe.db.exists("Guardian", {"user": g.email}) else None,
					}
				)
				gdoc.flags.ignore_permissions = True
				gdoc.insert()
				guardian = gdoc.name
			guardians.append({"guardian": guardian, "relation": g.relation, "is_primary": g.is_primary})

		student = frappe.get_doc(
			{
				"doctype": "Student",
				"first_name": self.first_name,
				"middle_name": self.middle_name,
				"last_name": self.last_name,
				"date_of_birth": self.date_of_birth,
				"gender": self.gender,
				"blood_group": self.blood_group,
				"student_photo": self.student_photo,
				"email": self.email,
				"mobile_number": self.mobile_number,
				"current_address": self.current_address,
				"permanent_address": self.permanent_address,
				"previous_school": self.previous_school,
				"school": self.school,
				"student_admission": self.name,
				"joining_date": today(),
				"student_status": "Active",
				"guardians": guardians,
				"documents": [
					{"document_type": d.document_type, "attachment": d.attachment, "remarks": d.remarks}
					for d in self.documents
					if d.attachment
				],
			}
		)
		student.flags.ignore_permissions = True
		student.insert()
		return student.name


def find_duplicate_students(first_name, last_name, date_of_birth, exclude=None):
	return [
		r[0]
		for r in frappe.db.sql(
			"""select name from `tabStudent` where lower(first_name) = lower(%(first)s)
			and lower(ifnull(last_name, '')) = lower(%(last)s) and date_of_birth = %(dob)s and name != %(ex)s""",
			{"first": first_name, "last": last_name or "", "dob": date_of_birth, "ex": exclude or ""},
		)
	]
