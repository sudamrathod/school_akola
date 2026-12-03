# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Whitelisted endpoints: portal data, homework submission, payment gateway webhook."""

import hashlib
import hmac
import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, flt, getdate, nowdate

from school_management.utils import (
	get_active_enrollment,
	get_attendance_summary,
	get_students_for_user,
	has_any_role,
	notify_guardians,
)

STAFF_APP_ROLES = {
	"System Manager", "School Admin", "Principal", "Admission Officer", "School Accountant", "Teacher",
	"Class Teacher", "Librarian", "Transport Manager",
}


def check_app_permission():
	return frappe.session.user == "Administrator" or has_any_role(STAFF_APP_ROLES)


def _ensure_student_access(student):
	if frappe.session.user == "Guest":
		raise frappe.PermissionError
	if student in get_students_for_user():
		return
	if has_any_role(STAFF_APP_ROLES) and frappe.has_permission("Student", "read", student):
		return
	frappe.throw(_("Not permitted"), frappe.PermissionError)


# ------------------------------------------------------------------ portal
@frappe.whitelist()
def get_my_students():
	students = get_students_for_user()
	return frappe.get_all("Student", filters={"name": ("in", students or [""])},
		fields=["name", "student_name", "student_photo", "student_status"], order_by="student_name")


@frappe.whitelist()
def get_portal_data(student):
	"""Everything the parent/student portal shows for one student (server-side filtered)."""
	_ensure_student_access(student)
	enr = get_active_enrollment(student)
	data = frappe._dict(student=frappe.db.get_value("Student", student,
		["name", "student_name", "student_photo", "gr_number", "date_of_birth", "student_status"], as_dict=True),
		enrollment=enr)
	year = enr.academic_year if enr else None
	data.attendance = get_attendance_summary(student, academic_year=year) if year else {}
	data.recent_absences = frappe.db.sql(
		"""select sa.attendance_date, sa.session, ar.attendance_status, ar.remarks
		from `tabAttendance Row` ar join `tabStudent Attendance` sa on sa.name = ar.parent
		where sa.docstatus = 1 and ar.student = %s and ar.attendance_status != 'Present'
		order by sa.attendance_date desc limit 10""", student, as_dict=True)
	data.invoices = frappe.get_all("Fee Invoice", filters={"student": student, "docstatus": 1},
		fields=["name", "posting_date", "due_date", "grand_total", "paid_amount", "outstanding_amount", "status", "instalment"],
		order_by="due_date desc", limit=20)
	data.payments = frappe.get_all("Fee Payment", filters={"student": student, "docstatus": 1},
		fields=["name", "posting_date", "paid_amount", "mode_of_payment", "reference_no"], order_by="posting_date desc", limit=20)
	data.results = frappe.get_all("Student Result", filters={"student": student, "publication_status": "Published"},
		fields=["name", "exam_name", "percentage", "grade", "result_status", "rank", "published_on"],
		order_by="published_on desc")
	for r in data.results:
		r.subjects = frappe.get_all("Result Subject Row", filters={"parent": r.name, "parenttype": "Student Result"},
			fields=["subject", "maximum_marks", "obtained_marks", "grade", "result"], order_by="idx")
	data.homework, data.timetable, data.exams = [], [], []
	if enr:
		data.homework = frappe.db.sql(
			"""select hw.name, hw.title, hw.subject, hw.due_date, hw.instructions, hw.homework_status,
				hs.name as submission, hs.status as submission_status, hs.score, hs.feedback
			from `tabHomework` hw left join `tabHomework Submission` hs on hs.homework = hw.name and hs.student = %(student)s
			where hw.docstatus = 1 and hw.division = %(division)s and hw.academic_year = %(year)s
			order by hw.due_date desc limit 30""",
			{"student": student, "division": enr.division, "year": enr.academic_year}, as_dict=True)
		tt = frappe.db.sql(
			"""select name from `tabClass Timetable` where docstatus = 1 and division = %(d)s and effective_from <= %(t)s
			and ifnull(effective_to, '9999-12-31') >= %(t)s order by effective_from desc limit 1""",
			{"d": enr.division, "t": nowdate()})
		if tt:
			data.timetable = frappe.db.sql(
				"""select ts.weekday, ts.period, p.start_time, p.end_time, ts.subject, ts.teacher_name, ts.room
				from `tabTimetable Slot` ts left join `tabPeriod` p on p.name = ts.period
				where ts.parent = %s order by field(ts.weekday, 'Monday','Tuesday','Wednesday','Thursday','Friday',
				'Saturday','Sunday'), p.period_number""", tt[0][0], as_dict=True)
		data.exams = frappe.db.sql(
			"""select es.exam_name, r.subject, r.exam_date, r.start_time, r.end_time, r.room
			from `tabExam Subject Row` r join `tabExam Schedule` es on es.name = r.parent
			where es.academic_year = %s and es.school_class = %s and r.exam_date >= %s order by r.exam_date, r.start_time""",
			(enr.academic_year, enr.school_class, nowdate()), as_dict=True)
	data.library = frappe.get_all("Book Issue", filters={"member_type": "Student", "member": student, "docstatus": 1, "status": "Issued"},
		fields=["book_title", "issue_date", "due_date"])
	data.transport = frappe.get_all("Transport Assignment", filters={"student": student, "docstatus": 1, "status": "Active"},
		fields=["route", "stop", "pickup_time", "drop_time", "start_date", "end_date"])
	return data


@frappe.whitelist()
def submit_homework(homework, student, content=None, attachment=None):
	_ensure_student_access(student)
	if not ((content or "").strip() or attachment):
		frappe.throw(_("Write an answer or attach a file"))
	name = frappe.db.get_value("Homework Submission", {"homework": homework, "student": student})
	doc = frappe.get_doc("Homework Submission", name) if name else frappe.get_doc(
		{"doctype": "Homework Submission", "homework": homework, "student": student})
	if doc.status in ("Submitted", "Late", "Reviewed"):
		frappe.throw(_("Homework already submitted"))
	doc.content = frappe.utils.sanitize_html(content or "")
	if attachment:
		doc.attachment = attachment
	doc.flags.ignore_permissions = True  # access verified above via guardian/student linkage
	doc.save()
	return {"status": doc.status, "name": doc.name}


# ------------------------------------------------------------------ desk helpers
@frappe.whitelist()
def notify_exam_timetable(exam_schedule):
	exam = frappe.get_doc("Exam Schedule", exam_schedule)
	exam.check_permission("write")
	rows = "".join(
		f"<tr><td>{r.subject}</td><td>{frappe.format(r.exam_date, 'Date') if r.exam_date else '-'}</td>"
		f"<td>{r.start_time or ''} - {r.end_time or ''}</td><td>{r.room or ''}</td></tr>"
		for r in exam.subjects
	)
	message = (
		_("Dear Parent,<br><br>The timetable for <b>{0}</b> is:").format(exam.exam_name)
		+ f"<br><table border='1' cellpadding='4'><tr><th>Subject</th><th>Date</th><th>Time</th><th>Room</th></tr>{rows}</table>"
		+ (f"<br>{exam.instructions}" if exam.instructions else "")
	)
	students = frappe.get_all("Student Enrollment", filters={"academic_year": exam.academic_year,
		"school_class": exam.school_class, "status": "Active"}, pluck="student")
	frappe.enqueue(_bulk_notify, students=students, subject=_("Exam timetable: {0}").format(exam.exam_name),
		message=message, ref=("Exam Schedule", exam.name), enqueue_after_commit=True)
	return len(students)


def _bulk_notify(students, subject, message, ref):
	for s in students:
		notify_guardians(s, subject, message, *ref)


@frappe.whitelist()
def get_current_enrollment(student):
	frappe.has_permission("Student", "read", student, throw=True)
	return get_active_enrollment(student)


@frappe.whitelist()
def get_dashboard_data():
	"""Numbers for the desk dashboard page / workspace."""
	from school_management.utils import get_current_academic_year

	year = get_current_academic_year()
	today = nowdate()
	att = frappe.db.sql(
		"""select ar.attendance_status, count(*) from `tabAttendance Row` ar join `tabStudent Attendance` sa
		on sa.name = ar.parent where sa.docstatus = 1 and sa.attendance_date = %s group by ar.attendance_status""", today)
	att = dict(att)
	fees = frappe.db.sql(
		"""select ifnull(sum(grand_total), 0), ifnull(sum(paid_amount), 0), ifnull(sum(outstanding_amount), 0)
		from `tabFee Invoice` where docstatus = 1 and academic_year = %s""", year)[0]
	return {
		"academic_year": year,
		"active_students": frappe.db.count("Student", {"student_status": "Active"}),
		"present_today": cint(att.get("Present")) + cint(att.get("Late")),
		"absent_today": cint(att.get("Absent")),
		"fee_billed": flt(fees[0]), "fee_collected": flt(fees[1]), "fee_outstanding": flt(fees[2]),
		"pending_admissions": frappe.db.count("Student Admission", {"status": ("in", ("Submitted", "Under Review"))}),
		"overdue_books": frappe.db.count("Book Issue", {"docstatus": 1, "status": "Issued", "due_date": ("<", today)}),
	}


# ------------------------------------------------------------------ payment gateway
@frappe.whitelist(allow_guest=True, methods=["POST"])
def payment_webhook():
	"""Generic signed webhook for online fee payments.

	Expected JSON body: {"transaction_id", "student", "amount", "status", "invoices": [[invoice, amount], ...]}
	Header ``X-School-Signature`` = hex HMAC-SHA256 of the raw body using site_config
	``school_payment_webhook_secret``. ``transaction_id`` is the idempotency key."""
	secret = frappe.conf.get("school_payment_webhook_secret")
	raw = frappe.request.get_data() or b""
	signature = frappe.get_request_header("X-School-Signature") or ""
	if not secret or not hmac.compare_digest(hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest(), signature):
		frappe.local.response.http_status_code = 401
		return {"ok": False, "error": "invalid signature"}
	try:
		payload = json.loads(raw)
		if payload.get("status") != "success":
			return {"ok": True, "ignored": True}
		mode = frappe.conf.get("school_payment_mode_of_payment") or "Online Payment"
		if not frappe.db.exists("Mode of Payment", mode):
			frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": mode, "type": "Bank"}).insert(ignore_permissions=True)
		if not frappe.db.exists("Student", payload["student"]):
			raise frappe.DoesNotExistError
		from school_management.fees.doctype.fee_payment.fee_payment import record_gateway_payment

		frappe.set_user("Administrator")
		receipt = record_gateway_payment(payload["student"], flt(payload["amount"]), mode,
			str(payload["transaction_id"]), payload.get("invoices"))
		return {"ok": True, "receipt": receipt}
	except Exception:
		frappe.log_error(title="School payment webhook failed")
		frappe.local.response.http_status_code = 400
		return {"ok": False, "error": "could not process payment"}


# ------------------------------------------------------------------ online admission (public)
def _school_info():
	school = frappe.db.get_single_value("School Settings", "default_school")
	info = frappe.db.get_value("School", school, ["school_name", "logo", "city", "phone", "email", "affiliation_board"],
		as_dict=True) if school else None
	return info or frappe._dict(school_name=_("Our School"))


@frappe.whitelist(allow_guest=True)
def get_admission_options():
	years = frappe.get_all("Academic Year", filters={"status": ("!=", "Closed")}, fields=["name", "start_date"],
		order_by="start_date desc")
	classes = frappe.get_all("School Class", fields=["name", "sequence"], order_by="sequence asc")
	return {"school": _school_info(), "years": [y.name for y in years], "classes": [c.name for c in classes],
		"current_year": frappe.db.get_single_value("School Settings", "current_academic_year")}


def _clean(v, maxlen=140):
	v = frappe.utils.strip_html(str(v or "")).strip()
	return v[:maxlen]


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def apply_for_admission(**data):
	"""Public online admission. Creates a Submitted Student Admission and (optionally) a parent portal login."""
	from frappe.utils import validate_email_address

	d = frappe._dict({k: _clean(v, 500 if "address" in k else 140) for k, v in data.items() if k not in ("cmd", "password")})
	required = {"first_name": _("Student first name"), "date_of_birth": _("Date of birth"), "gender": _("Gender"),
		"applying_for_class": _("Class"), "academic_year": _("Academic year"), "guardian_name": _("Parent name"),
		"relation": _("Relation"), "guardian_phone": _("Parent mobile"), "guardian_email": _("Parent email")}
	missing = [label for key, label in required.items() if not d.get(key)]
	if missing:
		frappe.throw(_("Please fill: {0}").format(", ".join(missing)))
	email = validate_email_address(d.guardian_email, throw=True).lower()
	if getdate(d.date_of_birth) >= getdate(nowdate()):
		frappe.throw(_("Date of birth must be in the past"))
	if frappe.db.get_value("Academic Year", d.academic_year, "status") in (None, "Closed"):
		frappe.throw(_("Admissions are not open for {0}").format(d.academic_year))
	if not frappe.db.exists("School Class", d.applying_for_class):
		frappe.throw(_("Invalid class"))
	if d.gender not in ("Male", "Female", "Other") or d.relation not in ("Father", "Mother", "Guardian", "Grandparent", "Sibling", "Other"):
		frappe.throw(_("Invalid gender or relation"))

	user = frappe.session.user
	password = data.get("password")
	if user == "Guest" and password:
		if frappe.db.exists("User", email):
			frappe.throw(_("An account with {0} already exists. Please log in first and then apply.").format(email),
				title=_("Account exists"))
		if len(password) < 8 or password.isdigit() or password.isalpha():
			frappe.throw(_("Password must be at least 8 characters and contain letters and numbers"))

	guardians = [{"guardian_name": d.guardian_name, "relation": d.relation, "phone": d.guardian_phone, "email": email,
		"occupation": d.occupation, "is_primary": 1}]
	if d.guardian2_name and d.guardian2_phone:
		guardians.append({"guardian_name": d.guardian2_name, "relation": d.guardian2_relation or "Mother",
			"phone": d.guardian2_phone, "email": d.guardian2_email or None})

	real_user = user
	try:
		frappe.set_user("Administrator")  # the public form acts on behalf of the school; workflow needs a role
		new_user = None
		if real_user == "Guest" and password:
			from frappe.utils.password import update_password

			first, *rest = d.guardian_name.split(" ", 1)
			u = frappe.get_doc({"doctype": "User", "email": email, "first_name": first, "last_name": rest[0] if rest else None,
				"user_type": "Website User", "send_welcome_email": 0, "mobile_no": d.guardian_phone})
			u.insert(ignore_permissions=True)
			update_password(u.name, password)
			new_user = u.name
		adm = frappe.get_doc({
			"doctype": "Student Admission", "application_source": "Online", "application_date": nowdate(),
			"academic_year": d.academic_year, "applying_for_class": d.applying_for_class,
			"school": frappe.db.get_single_value("School Settings", "default_school"),
			"first_name": d.first_name, "middle_name": d.middle_name, "last_name": d.last_name,
			"date_of_birth": d.date_of_birth, "gender": d.gender, "blood_group": d.blood_group if d.blood_group in
			("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-") else None,
			"email": d.student_email or None, "mobile_number": d.guardian_phone,
			"current_address": d.current_address, "permanent_address": d.current_address,
			"previous_school": d.previous_school, "previous_class": d.previous_class, "guardians": guardians,
		})
		adm.insert(ignore_permissions=True)
		adm.status = "Submitted"
		adm.save(ignore_permissions=True)
		owner = new_user or (real_user if real_user != "Guest" else None)
		if owner:
			adm.db_set("owner", owner, update_modified=False)
	finally:
		frappe.set_user(real_user)
	if new_user:
		frappe.local.login_manager.login_as(new_user)
	return {"application": adm.name, "status": adm.status, "logged_in": bool(new_user) or real_user != "Guest"}


@frappe.whitelist()
def get_my_applications():
	user = frappe.session.user
	if user == "Guest":
		return []
	email = frappe.db.get_value("User", user, "email") or user
	by_email = frappe.get_all("Admission Guardian", filters={"email": email, "parenttype": "Student Admission"}, pluck="parent")
	names = set(by_email) | set(frappe.get_all("Student Admission", filters={"owner": user}, pluck="name"))
	return frappe.get_all("Student Admission", filters={"name": ("in", list(names) or [""])},
		fields=["name", "applicant_name", "applying_for_class", "academic_year", "status", "application_date",
			"decision_remarks", "student"], order_by="creation desc")


@frappe.whitelist()
def search_students(txt=""):
	"""Staff-only student lookup for the portal preview."""
	if not has_any_role(STAFF_APP_ROLES):
		raise frappe.PermissionError
	txt = f"%{txt.strip()}%"
	return frappe.get_list("Student", or_filters={"student_name": ("like", txt), "name": ("like", txt), "gr_number": ("like", txt)},
		fields=["name", "student_name", "student_photo"], limit_page_length=12, order_by="student_name")
