# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Shared helpers used across all School Management modules."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

PRIVILEGED_ROLES = {"System Manager", "School Admin", "Principal"}
PORTAL_ROLES = {"Guardian", "Student"}


# ------------------------------------------------------------------ settings
def get_settings():
	return frappe.get_cached_doc("School Settings")


def get_current_academic_year(date=None):
	"""Configured current year, else the Active year containing `date`."""
	settings = get_settings()
	if settings.current_academic_year and not date:
		return settings.current_academic_year
	date = getdate(date or nowdate())
	year = frappe.db.get_value(
		"Academic Year",
		{"start_date": ("<=", date), "end_date": (">=", date), "status": ("!=", "Closed")},
		"name",
		order_by="start_date desc",
	)
	return year or settings.current_academic_year


# ------------------------------------------------------------------ roles / scope
def has_any_role(roles, user=None):
	return bool(set(frappe.get_roles(user or frappe.session.user)) & set(roles))


def is_privileged(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or has_any_role(PRIVILEGED_ROLES, user)


def is_portal_user(user=None):
	"""True for users who are only Guardian/Student (no staff role)."""
	user = user or frappe.session.user
	if user in ("Administrator", "Guest"):
		return False
	roles = set(frappe.get_roles(user)) - {"All", "Guest"}
	return bool(roles) and roles <= PORTAL_ROLES


def get_teacher_for_user(user=None):
	user = user or frappe.session.user
	return frappe.db.get_value("Teacher", {"user_id": user, "status": "Active"}, "name")


def get_teacher_scope(teacher, academic_year=None):
	"""Return list of dicts (school_class, division, subject) the teacher may work with.

	A blank division means all divisions of the class; subject None means all subjects
	(class teacher of the division)."""
	filters = {"teacher": teacher}
	if academic_year:
		filters["academic_year"] = academic_year
	scope = frappe.get_all("Teacher Allocation", filters=filters, fields=["school_class", "division", "subject"])
	for d in frappe.get_all("Division", filters={"class_teacher": teacher}, fields=["school_class", "name"]):
		scope.append(frappe._dict(school_class=d.school_class, division=d.name, subject=None))
	return scope


def teacher_has_access(teacher, school_class, division=None, subject=None, academic_year=None):
	for row in get_teacher_scope(teacher, academic_year):
		if row.school_class != school_class:
			continue
		if row.division and division and row.division != division:
			continue
		if subject and row.subject and row.subject != subject:
			continue
		return True
	return False


def validate_teacher_access(school_class, division=None, subject=None, academic_year=None, user=None):
	"""Raise PermissionError if a (non-privileged) teacher works outside their allocation."""
	user = user or frappe.session.user
	if is_privileged(user) or frappe.flags.in_install or frappe.flags.in_migrate:
		return
	if not has_any_role({"Teacher", "Class Teacher"}, user):
		return  # other staff roles are governed by DocType permissions
	if has_any_role({"School Admin"}, user):
		return
	teacher = get_teacher_for_user(user)
	if not teacher:
		frappe.throw(_("Your user is not linked to an active Teacher record."), frappe.PermissionError)
	if not teacher_has_access(teacher, school_class, division, subject, academic_year):
		msg = _("You are not allocated to Class {0}").format(frappe.bold(school_class))
		if division:
			msg += _(", Division {0}").format(frappe.bold(division))
		if subject:
			msg += _(", Subject {0}").format(frappe.bold(subject))
		frappe.throw(msg + ".", frappe.PermissionError, title=_("Not Allowed"))


# ------------------------------------------------------------------ enrollment helpers
def validate_division_class(division, school_class):
	if division and school_class and frappe.db.get_value("Division", division, "school_class") != school_class:
		frappe.throw(
			_("Division {0} does not belong to Class {1}").format(frappe.bold(division), frappe.bold(school_class))
		)


def get_active_enrollment(student, academic_year=None):
	filters = {"student": student, "status": "Active"}
	if academic_year:
		filters["academic_year"] = academic_year
	return frappe.db.get_value(
		"Student Enrollment",
		filters,
		["name", "academic_year", "school_class", "division", "roll_number", "fee_structure"],
		as_dict=True,
		order_by="enrollment_date desc",
	)


def get_enrolled_students(academic_year, school_class, division=None, date=None):
	"""Actively enrolled students (enrolled on or before `date`) ordered by roll number."""
	filters = {"academic_year": academic_year, "school_class": school_class, "status": "Active"}
	if division:
		filters["division"] = division
	if date:
		filters["enrollment_date"] = ("<=", getdate(date))
	return frappe.get_all(
		"Student Enrollment",
		filters=filters,
		fields=["name as enrollment", "student", "student_name", "roll_number", "division"],
		order_by="roll_number asc, student_name asc",
	)


# ------------------------------------------------------------------ grading
def get_grade(grading_scale, percentage):
	"""Return frappe._dict(grade, is_pass, grade_point) for a percentage."""
	percentage = flt(percentage, 2)
	bands = frappe.get_all(
		"Grade Band",
		filters={"parent": grading_scale, "parenttype": "Grading Scale"},
		fields=["grade", "minimum_percentage", "maximum_percentage", "is_pass", "grade_point"],
		order_by="minimum_percentage desc",
	)
	for b in bands:
		if flt(b.minimum_percentage) <= percentage <= flt(b.maximum_percentage):
			return frappe._dict(grade=b.grade, is_pass=cint(b.is_pass), grade_point=flt(b.grade_point))
	# fall into the nearest lower band when percentage sits in a gap (e.g. 89.5 between 89 and 90)
	for b in bands:
		if percentage >= flt(b.minimum_percentage):
			return frappe._dict(grade=b.grade, is_pass=cint(b.is_pass), grade_point=flt(b.grade_point))
	return frappe._dict(grade="", is_pass=0, grade_point=0)


# ------------------------------------------------------------------ attendance
def get_attendance_summary(student, from_date=None, to_date=None, academic_year=None):
	"""Count statuses from submitted attendance and compute percentage using School Settings rules."""
	conditions = ["sa.docstatus = 1", "ar.student = %(student)s"]
	values = {"student": student}
	if academic_year:
		conditions.append("sa.academic_year = %(academic_year)s")
		values["academic_year"] = academic_year
	if from_date:
		conditions.append("sa.attendance_date >= %(from_date)s")
		values["from_date"] = from_date
	if to_date:
		conditions.append("sa.attendance_date <= %(to_date)s")
		values["to_date"] = to_date
	rows = frappe.db.sql(
		f"""select ar.attendance_status as status, count(*) as cnt
		from `tabAttendance Row` ar join `tabStudent Attendance` sa on ar.parent = sa.name
		where {" and ".join(conditions)} group by ar.attendance_status""",
		values,
		as_dict=True,
	)
	counts = {r.status: r.cnt for r in rows}
	return compute_attendance_percentage(counts)


def compute_attendance_percentage(counts):
	settings = get_settings()
	present = cint(counts.get("Present"))
	late = cint(counts.get("Late"))
	half = cint(counts.get("Half Day"))
	absent = cint(counts.get("Absent"))
	leave = cint(counts.get("Leave"))
	attended = present + (late if cint(settings.count_late_as_present) else 0)
	attended += half * (0.5 if cint(settings.count_half_day_as_half) else 1)
	total = present + late + half + absent + (0 if cint(settings.exclude_leave_from_total) else leave)
	pct = flt(attended * 100.0 / total, 2) if total else 0.0
	return frappe._dict(
		present=present, absent=absent, late=late, half_day=half, leave=leave,
		total=total, attended=attended, percentage=pct,
	)


# ------------------------------------------------------------------ portal linkage
def get_students_for_user(user=None):
	"""Students a portal user (verified guardian or student) may see."""
	user = user or frappe.session.user
	if user in ("Guest", None):
		return []
	students = set(frappe.get_all("Student", filters={"user": user}, pluck="name"))
	guardians = frappe.get_all("Guardian", filters={"user": user, "is_verified": 1}, pluck="name")
	if guardians:
		students.update(
			frappe.get_all(
				"Student Guardian",
				filters={"guardian": ("in", guardians), "parenttype": "Student"},
				pluck="parent",
			)
		)
	return sorted(students)


def get_guardian_contacts(student, verified_only=True):
	rows = frappe.db.sql(
		"""select g.name, g.guardian_name, g.email, g.mobile_number, g.user, g.receive_email, g.receive_sms
		from `tabStudent Guardian` sg join `tabGuardian` g on g.name = sg.guardian
		where sg.parent = %s and sg.parenttype = 'Student' {0}""".format("and g.is_verified = 1" if verified_only else ""),
		student,
		as_dict=True,
	)
	return rows


# ------------------------------------------------------------------ notifications
def notify_guardians(student, subject, message, reference_doctype=None, reference_name=None):
	"""Email (and optionally SMS) all verified guardians of a student. Never raises."""
	settings = get_settings()
	try:
		contacts = get_guardian_contacts(student)
		emails = [c.email for c in contacts if c.email and cint(c.receive_email)]
		phones = [c.mobile_number for c in contacts if c.mobile_number and cint(c.receive_sms)]
		if emails:
			safe_sendmail(
				recipients=emails,
				subject=subject,
				message=message,
				reference_doctype=reference_doctype,
				reference_name=reference_name,
			)
		if phones and cint(settings.send_sms_notifications):
			send_sms(phones, frappe.utils.strip_html(message))
	except Exception:
		frappe.log_error(title=f"Guardian notification failed for {student}")


def safe_sendmail(**kwargs):
	"""Queue an email without ever breaking the business transaction (e.g. no outgoing account)."""
	if not cint(get_settings().send_email_notifications):
		return
	try:
		frappe.sendmail(**kwargs)
	except Exception:
		frappe.log_error(title="School email could not be queued")


def send_sms(numbers, message):
	try:
		from frappe.core.doctype.sms_settings.sms_settings import send_sms as _send

		if frappe.db.get_single_value("SMS Settings", "sms_gateway_url"):
			_send(numbers, message, success_msg=False)
	except Exception:
		frappe.log_error(title="School SMS failed")


def get_school_for(doc_school=None):
	return doc_school or get_settings().default_school
