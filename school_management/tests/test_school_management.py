# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""End-to-end tests for the core rules listed in SRS section 14."""

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, nowdate

from school_management.examination.results import generate_results
from school_management.fees.doctype.fee_invoice.fee_invoice import make_invoice

YEAR = "_T 2099-00"


def _get_or_make(doctype, name, values):
	if frappe.db.exists(doctype, name):
		return frappe.get_doc(doctype, name)
	return frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)


def setup_masters():
	today = getdate(nowdate())
	_get_or_make("School", "_T School", {"school_name": "_T School", "school_code": "_TSCH"})
	_get_or_make("Academic Year", YEAR, {"academic_year_name": YEAR, "school": "_T School",
		"start_date": add_days(today, -200), "end_date": add_days(today, 160), "status": "Active"})
	for s in ("_T Maths", "_T Science"):
		_get_or_make("Subject", s, {"subject_name": s, "subject_code": s.replace(" ", "")})
	_get_or_make("School Class", "_T Grade 1", {"class_name": "_T Grade 1", "school": "_T School", "sequence": 901,
		"subjects": [{"subject": "_T Maths"}, {"subject": "_T Science"}]})
	_get_or_make("School Class", "_T Grade 2", {"class_name": "_T Grade 2", "school": "_T School", "sequence": 902})
	_get_or_make("Division", "_T Grade 1-A", {"school_class": "_T Grade 1", "division_name": "A", "capacity": 3})
	_get_or_make("Division", "_T Grade 1-B", {"school_class": "_T Grade 1", "division_name": "B", "capacity": 30})
	_get_or_make("Division", "_T Grade 2-A", {"school_class": "_T Grade 2", "division_name": "A", "capacity": 30})
	if not frappe.db.exists("Mode of Payment", "Cash"):
		frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": "Cash", "type": "Cash"}).insert()
	if not frappe.db.exists("Fee Category", "Tuition Fee"):
		frappe.get_doc({"doctype": "Fee Category", "category_name": "Tuition Fee"}).insert()


def make_student(first, dob="2018-05-01"):
	g = frappe.get_doc({"doctype": "Guardian", "guardian_name": f"{first} Parent", "mobile_number": "9000000000",
		"email": f"{frappe.scrub(first)}.parent@example.com"}).insert()
	return frappe.get_doc({"doctype": "Student", "first_name": first, "last_name": "Test", "date_of_birth": dob,
		"gender": "Male", "school": "_T School", "guardians": [{"guardian": g.name, "relation": "Father"}]}).insert()


def enroll(student, division="_T Grade 1-A", school_class="_T Grade 1", **kw):
	return frappe.get_doc({"doctype": "Student Enrollment", "student": student, "academic_year": YEAR,
		"school_class": school_class, "division": division, "enrollment_date": add_days(nowdate(), -100), **kw}).insert()


class TestSchoolManagement(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		setup_masters()

	# ------------------------------------------------------------ enrollment
	def test_enrollment_rules(self):
		s = make_student("Enrol")
		with self.assertRaises(frappe.ValidationError):  # division of another class
			enroll(s.name, division="_T Grade 2-A")
		e = enroll(s.name, division="_T Grade 1-B")
		self.assertTrue(e.roll_number >= 1)
		with self.assertRaises(frappe.ValidationError):  # duplicate active enrollment
			enroll(s.name, division="_T Grade 1-B")

	def test_division_capacity(self):
		existing = frappe.db.count("Student Enrollment", {"division": "_T Grade 1-A", "academic_year": YEAR, "status": "Active"})
		for i in range(3 - existing):
			enroll(make_student(f"Cap{i}").name)
		with self.assertRaises(frappe.ValidationError):
			enroll(make_student("Cap overflow").name)

	def test_gr_number_unique(self):
		a = make_student("GrA")
		a.gr_number = "_TGR1"
		a.save()
		b = make_student("GrB")
		b.gr_number = "_TGR1"
		self.assertRaises(frappe.ValidationError, b.save)

	# ------------------------------------------------------------ admission
	def test_admission_to_enrollment(self):
		adm = frappe.get_doc({"doctype": "Student Admission", "academic_year": YEAR, "applying_for_class": "_T Grade 1",
			"first_name": "Admit", "last_name": "Kid", "date_of_birth": "2019-01-01", "gender": "Female",
			"guardians": [{"guardian_name": "Admit Mother", "relation": "Mother", "phone": "9111111111"}],
			"documents": [{"document_type": "Birth Certificate", "attachment": "/files/x.pdf", "verified": 1}]}).insert()
		for action in ("Submit", "Start Review", "Approve"):
			adm = apply_workflow(adm, action)
		self.assertEqual(adm.status, "Approved")
		adm.reload()
		adm.division = "_T Grade 1-B"
		adm.save()
		adm = apply_workflow(adm, "Enroll")
		adm.reload()
		self.assertTrue(adm.student and adm.student_enrollment)
		self.assertEqual(frappe.db.get_value("Student Enrollment", adm.student_enrollment, "status"), "Active")
		# duplicate student is detected for a second application
		adm2 = frappe.get_doc({"doctype": "Student Admission", "academic_year": "_T 2099-00", "applying_for_class": "_T Grade 1",
			"first_name": "Admit", "last_name": "Kid", "date_of_birth": "2019-01-01", "gender": "Female",
			"guardians": [{"guardian_name": "Admit Mother", "relation": "Mother", "phone": "9111111111"}]}).insert()
		self.assertRaises(frappe.ValidationError, apply_workflow, adm2, "Submit")  # duplicate application this year

	def test_rejected_admission_needs_no_enrollment(self):
		adm = frappe.get_doc({"doctype": "Student Admission", "academic_year": YEAR, "applying_for_class": "_T Grade 1",
			"first_name": "Reject", "date_of_birth": "2019-02-01", "gender": "Male",
			"guardians": [{"guardian_name": "R Parent", "relation": "Father", "phone": "9222222222"}]}).insert()
		for action in ("Submit", "Start Review", "Reject"):
			adm = apply_workflow(adm, action)
		self.assertEqual(adm.status, "Rejected")
		self.assertFalse(adm.student_enrollment)

	# ------------------------------------------------------------ attendance
	def test_attendance_duplicate_and_enrolled_only(self):
		s1, s2 = make_student("Att1"), make_student("Att2")
		enroll(s1.name, division="_T Grade 1-B")
		att = frappe.get_doc({"doctype": "Student Attendance", "attendance_date": nowdate(), "academic_year": YEAR,
			"school_class": "_T Grade 1", "division": "_T Grade 1-B"})
		att.get_students()
		self.assertIn(s1.name, [r.student for r in att.attendance])
		att.append("attendance", {"student": s2.name, "attendance_status": "Present"})
		self.assertRaises(frappe.ValidationError, att.insert)  # s2 not enrolled
		att.attendance = [r for r in att.attendance if r.student != s2.name]
		att.attendance[0].attendance_status = "Absent"
		att.insert()
		att.submit()
		dup = frappe.copy_doc(att)
		self.assertRaises(frappe.ValidationError, dup.insert)
		future = frappe.copy_doc(att)
		future.attendance_date = add_days(nowdate(), 2)
		self.assertRaises(frappe.ValidationError, future.insert)

	# ------------------------------------------------------------ fees
	def _structure(self):
		name = frappe.db.get_value("Fee Structure", {"academic_year": YEAR, "school_class": "_T Grade 1", "docstatus": 1})
		if name:
			return name
		fs = frappe.get_doc({"doctype": "Fee Structure", "structure_name": "_T FS", "academic_year": YEAR,
			"school_class": "_T Grade 1", "items": [{"fee_category": "Tuition Fee", "amount": 10000}],
			"instalments": [{"instalment_name": "Term 1", "due_date": add_days(nowdate(), 10), "percentage": 50},
				{"instalment_name": "Term 2", "due_date": add_days(nowdate(), 100), "percentage": 50}]}).insert()
		fs.submit()
		return fs.name

	def test_fee_lifecycle(self):
		fs = self._structure()
		s = make_student("Fee")
		e = enroll(s.name, division="_T Grade 1-B")
		frappe.get_doc({"doctype": "Fee Concession", "student": s.name, "academic_year": YEAR, "concession_type": "Merit",
			"discount_type": "Percentage", "value": 10, "reason": "test"}).insert().submit()
		inv = make_invoice(e.name, fs, "Term 1")
		inv.insert()
		inv.submit()
		self.assertEqual(inv.grand_total, 4500)  # 50% of 10000 less 10%
		inv.reload()
		self.assertEqual(inv.status, "Unpaid")

		pay = frappe.get_doc({"doctype": "Fee Payment", "student": s.name, "mode_of_payment": "Cash", "paid_amount": 2000,
			"allocations": [{"fee_invoice": inv.name, "allocated_amount": 2500}]})
		self.assertRaises(frappe.ValidationError, pay.insert)  # allocated > paid
		pay.allocations[0].allocated_amount = 2000
		pay.insert()
		pay.submit()
		inv.reload()
		self.assertEqual((inv.paid_amount, inv.outstanding_amount, inv.status), (2000, 2500, "Partly Paid"))

		over = frappe.get_doc({"doctype": "Fee Payment", "student": s.name, "mode_of_payment": "Cash", "paid_amount": 3000,
			"allocations": [{"fee_invoice": inv.name, "allocated_amount": 3000}]})
		self.assertRaises(frappe.ValidationError, over.insert)  # beyond outstanding

		refund = frappe.get_doc({"doctype": "Fee Refund", "student": s.name, "fee_payment": pay.name, "fee_invoice": inv.name,
			"refund_amount": 500, "mode_of_payment": "Cash", "reason": "test"}).insert()
		refund.submit()
		inv.reload()
		self.assertEqual(inv.outstanding_amount, 3000)

		wo = frappe.get_doc({"doctype": "Fee Write Off", "fee_invoice": inv.name, "amount": 3000, "reason": "test"}).insert()
		wo.submit()
		inv.reload()
		self.assertEqual((inv.outstanding_amount, inv.status), (0, "Paid"))
		wo.cancel()
		refund.cancel()
		pay.cancel()
		inv.reload()
		self.assertEqual((inv.paid_amount, inv.outstanding_amount), (0, 4500))

	def test_fee_schedule_bulk_is_idempotent(self):
		fs = self._structure()
		s = make_student("Bulk")
		enroll(s.name, division="_T Grade 1-B")
		sched = frappe.get_doc({"doctype": "Fee Schedule", "academic_year": YEAR, "school_class": "_T Grade 1",
			"division": "_T Grade 1-B", "fee_structure": fs, "instalment": "Term 2", "posting_date": nowdate(),
			"due_date": add_days(nowdate(), 100)}).insert()
		sched.submit()
		count = frappe.db.count("Fee Invoice", {"student": s.name, "instalment": "Term 2", "docstatus": 1})
		self.assertEqual(count, 1)
		from school_management.fees.doctype.fee_schedule.fee_schedule import generate_invoices

		self.assertEqual(generate_invoices(sched.name), 0)

	# ------------------------------------------------------------ exams
	def test_exam_marks_grades_and_lock(self):
		students = [make_student(f"Exam{i}") for i in range(3)]
		for st in students:
			enroll(st.name, division="_T Grade 1-B", school_class="_T Grade 1")
		exam = frappe.get_doc({"doctype": "Exam Schedule", "exam_name": "_T Unit Test", "examination_type": "Unit Test",
			"academic_year": YEAR, "school_class": "_T Grade 1", "grading_scale": "Standard Grading",
			"subjects": [{"subject": "_T Maths", "maximum_marks": 50, "passing_marks": 17},
				{"subject": "_T Science", "maximum_marks": 50, "passing_marks": 17}]}).insert()
		exam = apply_workflow(exam, "Open Marks Entry")
		bad = frappe.get_doc({"doctype": "Student Assessment", "exam_schedule": exam.name, "student": students[0].name,
			"marks": [{"subject": "_T Maths", "obtained_marks": 51}, {"subject": "_T Science", "obtained_marks": 10}]})
		self.assertRaises(frappe.ValidationError, bad.insert)
		marks = [(45, 47), (45, 47), (10, 30)]
		enrolled = frappe.get_all("Student Enrollment", filters={"academic_year": YEAR, "school_class": "_T Grade 1",
			"status": "Active"}, pluck="student")
		for st in enrolled:
			m = marks[[x.name for x in students].index(st)] if st in [x.name for x in students] else (30, 30)
			frappe.get_doc({"doctype": "Student Assessment", "exam_schedule": exam.name, "student": st,
				"marks": [{"subject": "_T Maths", "obtained_marks": m[0]}, {"subject": "_T Science", "obtained_marks": m[1]}]}
			).insert().submit()
		exam.reload()
		exam = apply_workflow(exam, "Submit Marks")
		r0 = frappe.get_doc("Student Result", frappe.db.get_value("Student Result", {"exam_schedule": exam.name, "student": students[0].name}))
		r2 = frappe.get_doc("Student Result", frappe.db.get_value("Student Result", {"exam_schedule": exam.name, "student": students[2].name}))
		self.assertEqual((r0.percentage, r0.grade, r0.result_status, r0.rank), (92, "A1", "Pass", 1))
		self.assertEqual(r2.result_status, "Fail")  # failed Maths (10 < 17)
		r1 = frappe.get_doc("Student Result", frappe.db.get_value("Student Result", {"exam_schedule": exam.name, "student": students[1].name}))
		self.assertEqual(r1.rank, 1)  # tie shares rank
		for action in ("Review", "Approve", "Publish"):
			exam.reload()
			exam = apply_workflow(exam, action)
		r0.reload()
		self.assertEqual(r0.publication_status, "Published")
		r0.teacher_remarks = "edit"
		self.assertRaises(frappe.ValidationError, r0.save)
		# authorised amendment keeps a revision
		a = frappe.get_doc("Student Assessment", frappe.db.get_value("Student Assessment", {"exam_schedule": exam.name, "student": students[2].name, "docstatus": 1}))
		a.cancel()
		amended = frappe.copy_doc(a)
		amended.docstatus = 0
		amended.amended_from = a.name
		amended.correction_reason = "re-evaluation"
		amended.marks[0].obtained_marks = 20
		amended.insert()
		amended.submit()
		r2.reload()
		self.assertEqual(r2.result_status, "Pass")
		self.assertEqual(len(r2.revisions), 1)

	# ------------------------------------------------------------ timetable
	def test_timetable_conflicts(self):
		if not frappe.db.exists("Period", "_T P1"):
			frappe.get_doc({"doctype": "Period", "period_name": "_T P1", "period_number": 91, "start_time": "08:00",
				"end_time": "08:40"}).insert()
		t = frappe.get_doc({"doctype": "Teacher", "first_name": "_T Teach", "status": "Active"}).insert()
		tt = frappe.get_doc({"doctype": "Class Timetable", "academic_year": YEAR, "school_class": "_T Grade 1",
			"division": "_T Grade 1-A", "effective_from": nowdate(),
			"slots": [{"weekday": "Monday", "period": "_T P1", "subject": "_T Maths", "teacher": t.name}]}).insert()
		tt.submit()
		other = frappe.get_doc({"doctype": "Class Timetable", "academic_year": YEAR, "school_class": "_T Grade 1",
			"division": "_T Grade 1-B", "effective_from": nowdate(),
			"slots": [{"weekday": "Monday", "period": "_T P1", "subject": "_T Science", "teacher": t.name}]}).insert()
		self.assertRaises(frappe.ValidationError, other.submit)  # teacher double-booked
		same = frappe.get_doc({"doctype": "Class Timetable", "academic_year": YEAR, "school_class": "_T Grade 1",
			"division": "_T Grade 1-B", "effective_from": nowdate(),
			"slots": [{"weekday": "Tuesday", "period": "_T P1", "subject": "_T Maths", "teacher": t.name},
				{"weekday": "Tuesday", "period": "_T P1", "subject": "_T Science", "teacher": t.name}]})
		self.assertRaises(frappe.ValidationError, same.insert)

	# ------------------------------------------------------------ library
	def test_library_issue_rules(self):
		book = frappe.get_doc({"doctype": "Book", "title": "_T Book"}).insert()
		copies = [frappe.get_doc({"doctype": "Book Copy", "accession_number": f"_TACC{i}", "book": book.name}).insert()
			for i in range(4)]
		s = make_student("Lib")
		enroll(s.name, division="_T Grade 1-B")
		issue = frappe.get_doc({"doctype": "Book Issue", "book_copy": copies[0].name, "member_type": "Student",
			"member": s.name, "issue_date": add_days(nowdate(), -20)}).insert()
		issue.submit()
		self.assertEqual(frappe.db.get_value("Book Copy", copies[0].name, "status"), "Issued")
		self.assertEqual(frappe.db.get_value("Book", book.name, "available_copies"), 3)
		s2 = make_student("Lib2")
		again = frappe.get_doc({"doctype": "Book Issue", "book_copy": copies[0].name, "member_type": "Student", "member": s2.name})
		self.assertRaises(frappe.ValidationError, again.insert)  # unavailable copy
		frappe.get_doc({"doctype": "Book Issue", "book_copy": copies[1].name, "member_type": "Student", "member": s.name}).insert().submit()
		limit = frappe.get_doc({"doctype": "Book Issue", "book_copy": copies[2].name, "member_type": "Student", "member": s.name})
		self.assertRaises(frappe.ValidationError, limit.insert)  # default limit 2
		ret = frappe.get_doc({"doctype": "Book Return", "book_issue": issue.name, "return_date": nowdate(), "condition": "Good"}).insert()
		self.assertEqual(ret.days_overdue, 6)
		ret.submit()
		self.assertEqual(frappe.db.get_value("Book Copy", copies[0].name, "status"), "Available")

	# ------------------------------------------------------------ transport
	def test_transport_capacity(self):
		v = _get_or_make("School Vehicle", "_T BUS 1", {"registration_number": "_T BUS 1", "capacity": 1})
		route = _get_or_make("Transport Route", "_T Route", {"route_name": "_T Route", "vehicle": v.name,
			"stops": [{"sequence": 1, "stop_name": "Gate", "pickup_time": "07:30"}]})
		a, b = make_student("Bus1"), make_student("Bus2")
		ea, eb = enroll(a.name, division="_T Grade 1-B"), enroll(b.name, division="_T Grade 1-B")
		frappe.get_doc({"doctype": "Transport Assignment", "student": a.name, "enrollment": ea.name, "route": route.name,
			"stop": "Gate", "start_date": nowdate()}).insert().submit()
		full = frappe.get_doc({"doctype": "Transport Assignment", "student": b.name, "enrollment": eb.name, "route": route.name,
			"stop": "Gate", "start_date": nowdate()})
		self.assertRaises(frappe.ValidationError, full.insert)

	# ------------------------------------------------------------ portal security
	def test_guardian_sees_only_verified_linked_students(self):
		from school_management.utils import get_students_for_user

		mine, other = make_student("Mine"), make_student("Other")
		user = frappe.get_doc({"doctype": "User", "email": "_t.guardian@example.com", "first_name": "G",
			"send_welcome_email": 0, "user_type": "Website User"}).insert()
		g = frappe.get_doc("Guardian", mine.guardians[0].guardian)
		g.user = user.name
		g.save()
		self.assertEqual(get_students_for_user(user.name), [])  # not verified yet
		g.is_verified = 1
		g.save()
		self.assertEqual(get_students_for_user(user.name), [mine.name])
		frappe.set_user(user.name)
		try:
			self.assertTrue(frappe.has_permission("Student", "read", mine.name))
			self.assertFalse(frappe.has_permission("Student", "read", other.name))
			visible = frappe.get_list("Student", pluck="name")
			self.assertEqual(visible, [mine.name])
			from school_management.api import get_portal_data

			self.assertRaises(frappe.PermissionError, get_portal_data, other.name)
		finally:
			frappe.set_user("Administrator")
