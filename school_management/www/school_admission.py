# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from school_management.api import get_admission_options

no_cache = 1


def get_context(context):
	opts = get_admission_options()
	context.school = opts["school"]
	context.years = opts["years"]
	context.classes = opts["classes"]
	context.current_year = opts["current_year"]
	context.is_guest = frappe.session.user == "Guest"
	context.user_email = "" if context.is_guest else frappe.db.get_value("User", frappe.session.user, "email")
	context.user_name = "" if context.is_guest else frappe.utils.get_fullname(frappe.session.user)
	context.title = _("Online Admission")
	context.show_sidebar = False
	context.no_breadcrumbs = True
	return context
