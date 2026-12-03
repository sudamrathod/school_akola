# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, date_diff, getdate, nowdate

from school_management.utils import (
	get_enrolled_students,
	get_settings,
	is_privileged,
	notify_guardians,
	validate_division_class,
	validate_teacher_access,
)

STATUS_FIELDS = {
	"Present": "present_count",
	"Absent": "absent_count",
	"Late": "late_count",
	"Leave": "leave_count",
	"Half Day": "half_day_count",
}


class StudentAttendance(Document):
	def validate(self):
		validate_division_class(self.division, self.school_class)
		self.validate_date()
		validate_teacher_access(self.school_class, self.division, academic_year=self.academic_year)
		self.validate_duplicate_sheet()
		self.validate_rows()
		self.set_summary()
		if self.amended_from and not (self.correction_reason or "").strip():
			frappe.throw(_("Correction Reason is mandatory when correcting submitted attendance"))
		if not self.marked_by:
			self.marked_by = frappe.session.user

	def validate_date(self):
		date = getdate(self.attendance_date)
		settings = get_settings()
		if date > getdate(nowdate()) and not (cint(settings.allow_future_attendance) and is_privileged()):
			frappe.throw(_("Attendance cannot be marked for a future date"))
		start, end = frappe.db.get_value("Academic Year", self.academic_year, ["start_date", "end_date"])
		if not getdate(start) <= date <= getdate(end):
			frappe.throw(_("Attendance date is outside Academic Year {0}").format(self.academic_year))
		limit = cint(settings.attendance_backdate_days)
		if limit and not self.amended_from and not is_privileged() and date_diff(nowdate(), date) > limit:
			frappe.throw(_("Attendance older than {0} days can only be marked by the School Admin or Principal").format(limit))

	def validate_duplicate_sheet(self):
		filters = {
			"attendance_date": self.attendance_date,
			"division": self.division,
			"session": self.session or ("is", "not set"),
			"docstatus": ("<", 2),
			"name": ("not in", [self.name, self.amended_from or ""]),
		}
		dup = frappe.db.get_value("Student Attendance", filters)
		if dup:
			frappe.throw(
				_("Attendance for {0} on {1} ({2}) already exists: {3}").format(
					self.division, frappe.format(self.attendance_date, "Date"), self.session or _("Full Day"),
					frappe.get_desk_link("Student Attendance", dup),
				),
				title=_("Duplicate Attendance"),
			)

	def validate_rows(self):
		if not self.attendance:
			frappe.throw(_("No students in attendance. Use <b>Get Students</b>."))
		enrollments = {
			e.student: e
			for e in frappe.get_all(
				"Student Enrollment",
				filters={"academic_year": self.academic_year, "school_class": self.school_class, "division": self.division},
				fields=["name", "student", "status", "enrollment_date", "roll_number", "student_name"],
			)
		}
		seen = set()
		for row in self.attendance:
			if row.student in seen:
				frappe.throw(_("Row {0}: Student {1} is repeated").format(row.idx, row.student_name or row.student))
			seen.add(row.student)
			enr = enrollments.get(row.student)
			if not enr or (not self.amended_from and enr.status != "Active"):
				frappe.throw(_("Row {0}: {1} is not actively enrolled in {2}").format(row.idx, row.student_name or row.student, self.division))
			if getdate(enr.enrollment_date) > getdate(self.attendance_date):
				frappe.throw(_("Row {0}: {1} was enrolled after {2}").format(row.idx, enr.student_name, self.attendance_date))
			row.enrollment = enr.name
			row.student_name = enr.student_name
			row.roll_number = enr.roll_number
		# same student cannot be marked in another sheet (e.g. another division) for the same date/session
		other = frappe.db.sql(
			"""select ar.student, sa.name from `tabAttendance Row` ar join `tabStudent Attendance` sa on sa.name = ar.parent
			where sa.attendance_date = %(date)s and ifnull(sa.session, '') = %(session)s and sa.docstatus < 2
			and sa.name not in %(exclude)s and ar.student in %(students)s limit 1""",
			{"date": self.attendance_date, "session": self.session or "", "exclude": (self.name or "", self.amended_from or ""),
				"students": tuple(seen)},
		)
		if other:
			frappe.throw(_("Student {0} already has attendance on this date in {1}").format(other[0][0], other[0][1]))

	def set_summary(self):
		self.total_students = len(self.attendance)
		for field in STATUS_FIELDS.values():
			self.set(field, 0)
		for row in self.attendance:
			field = STATUS_FIELDS.get(row.attendance_status)
			if field:
				self.set(field, cint(self.get(field)) + 1)

	@frappe.whitelist()
	def get_students(self):
		if not (self.academic_year and self.school_class and self.division and self.attendance_date):
			frappe.throw(_("Set Date, Academic Year, Class and Division first"))
		existing = {r.student: r for r in self.attendance}
		self.set("attendance", [])
		for s in get_enrolled_students(self.academic_year, self.school_class, self.division, self.attendance_date):
			prev = existing.get(s.student)
			self.append("attendance", {
				"student": s.student,
				"student_name": s.student_name,
				"roll_number": s.roll_number,
				"enrollment": s.enrollment,
				"attendance_status": prev.attendance_status if prev else "Present",
				"remarks": prev.remarks if prev else None,
			})
		self.set_summary()
		return len(self.attendance)

	def on_submit(self):
		if cint(get_settings().send_absent_notification):
			frappe.enqueue(send_absent_notifications, attendance=self.name, enqueue_after_commit=True, queue="short")

	def on_cancel(self):
		self.ignore_linked_doctypes = ("Version",)


def send_absent_notifications(attendance):
	doc = frappe.get_doc("Student Attendance", attendance)
	if doc.docstatus != 1:
		return
	date = frappe.format(doc.attendance_date, "Date")
	session = f" ({doc.session})" if doc.session else ""
	for row in doc.attendance:
		if row.attendance_status != "Absent":
			continue
		notify_guardians(
			row.student,
			_("Absence notification: {0} on {1}").format(row.student_name, date),
			_("Dear Parent,<br><br>{0} was marked <b>absent</b> on {1}{2}.<br>Please contact the class teacher if this is unexpected.").format(
				row.student_name, date, session
			),
			"Student Attendance",
			doc.name,
		)
