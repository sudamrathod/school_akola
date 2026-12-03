# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Record-level permissions (wired in hooks.py).

* Portal users (Guardian / Student roles only) see records of their own verified linked students.
* Teachers (without an admin role) see attendance / assessments / homework of allocated classes only.

Role permissions still decide *what* a role may do; these hooks decide *which records*.
"""

import frappe

from school_management.utils import (
	get_students_for_user,
	get_teacher_for_user,
	get_teacher_scope,
	has_any_role,
	is_portal_user,
)

ADMIN_ROLES = {"System Manager", "School Admin", "Principal", "Admission Officer", "School Accountant"}

# doctype -> (student field, extra SQL condition)
PORTAL_RULES = {
	"Student": ("name", ""),
	"Student Enrollment": ("student", ""),
	"Fee Invoice": ("student", "`tabFee Invoice`.docstatus = 1"),
	"Fee Payment": ("student", "`tabFee Payment`.docstatus = 1"),
	"Student Result": ("student", "`tabStudent Result`.publication_status = 'Published'"),
	"Homework Submission": ("student", ""),
	"Transport Assignment": ("student", "`tabTransport Assignment`.docstatus = 1"),
	"Book Issue": ("member", "`tabBook Issue`.member_type = 'Student'"),
}

TEACHER_SCOPED = ("Student Attendance", "Student Assessment", "Homework")


def _in(values):
	return ", ".join(frappe.db.escape(v) for v in values) or "''"


def _is_scoped_teacher(user):
	return has_any_role({"Teacher", "Class Teacher"}, user) and not has_any_role(ADMIN_ROLES, user)


def _teacher_condition(doctype, user):
	teacher = get_teacher_for_user(user)
	if not teacher:
		return "1=0"
	scope = get_teacher_scope(teacher)
	whole = {s.school_class for s in scope if not s.division}
	divisions = {s.division for s in scope if s.division}
	parts = []
	if whole:
		parts.append(f"`tab{doctype}`.school_class in ({_in(whole)})")
	if divisions:
		parts.append(f"`tab{doctype}`.division in ({_in(divisions)})")
	cond = " or ".join(parts) or "1=0"
	if doctype == "Homework":
		cond = f"({cond}) or `tabHomework`.owner = {frappe.db.escape(user)}"
	return f"({cond})"


def _portal_condition(doctype, user):
	students = get_students_for_user(user)
	if doctype == "Guardian":
		return f"`tabGuardian`.user = {frappe.db.escape(user)}"
	if doctype == "Homework":
		divisions = frappe.get_all("Student Enrollment", filters={"student": ("in", students or [""]), "status": "Active"},
			pluck="division")
		return f"(`tabHomework`.docstatus = 1 and `tabHomework`.division in ({_in(divisions)}))"
	field, extra = PORTAL_RULES[doctype]
	cond = f"`tab{doctype}`.`{field}` in ({_in(students)})"
	return f"({cond} and {extra})" if extra else f"({cond})"


def query_conditions(user=None, doctype=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	if is_portal_user(user) and (doctype in PORTAL_RULES or doctype in ("Guardian", "Homework")):
		return _portal_condition(doctype, user)
	if doctype in TEACHER_SCOPED and _is_scoped_teacher(user):
		return _teacher_condition(doctype, user)
	if doctype == "Homework Submission" and _is_scoped_teacher(user):
		return f"`tabHomework Submission`.homework in (select name from `tabHomework` where {_teacher_condition('Homework', user)})"
	return ""


def has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	doctype = doc.doctype
	if is_portal_user(user):
		students = get_students_for_user(user)
		if doctype == "Guardian":
			return doc.user == user
		if doctype == "Homework":
			divisions = frappe.get_all("Student Enrollment", filters={"student": ("in", students or [""]),
				"status": "Active"}, pluck="division")
			return doc.docstatus == 1 and doc.division in divisions
		if doctype in PORTAL_RULES:
			field = PORTAL_RULES[doctype][0]
			if doc.get(field) not in students:
				return False
			if doctype == "Student Result" and doc.publication_status != "Published":
				return False
			if doctype in ("Fee Invoice", "Fee Payment", "Transport Assignment") and doc.docstatus != 1:
				return False
			if doctype == "Book Issue" and doc.member_type != "Student":
				return False
			if doctype == "Homework Submission" and ptype not in ("read", "print", "write", "create"):
				return False
			return True
		return True  # role permissions decide
	if doctype in TEACHER_SCOPED and _is_scoped_teacher(user):
		if doc.is_new() or ptype == "create":
			return True  # validated in controller (validate_teacher_access)
		teacher = get_teacher_for_user(user)
		if not teacher:
			return False
		if doctype == "Homework" and doc.owner == user:
			return True
		for s in get_teacher_scope(teacher):
			if s.school_class == doc.school_class and (not s.division or s.division == doc.division):
				return True
		return False
	return True  # no record-level opinion; role permissions decide
