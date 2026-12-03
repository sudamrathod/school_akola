# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from school_management.api import STAFF_APP_ROLES, _school_info, get_my_applications
from school_management.utils import get_students_for_user, has_any_role

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/school-portal"
		raise frappe.Redirect
	students = get_students_for_user()
	context.students = frappe.get_all("Student", filters={"name": ("in", students or [""])},
		fields=["name", "student_name", "student_photo"], order_by="student_name")
	context.is_staff = has_any_role(STAFF_APP_ROLES) or frappe.session.user == "Administrator"
	context.applications = get_my_applications()
	context.awaiting_verification = bool(
		frappe.db.exists("Guardian", {"user": frappe.session.user, "is_verified": 0})
	) and not students
	context.school = _school_info()
	context.full_name = frappe.utils.get_fullname(frappe.session.user)
	context.title = _("School Portal")
	context.show_sidebar = False
	context.no_breadcrumbs = True
	return context
