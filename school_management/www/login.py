# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""School-branded login page. Overrides Frappe's /login while reusing its context
(redirects, social login providers, LDAP flags, etc.)."""

import frappe
from frappe import _
from frappe.www.login import get_context as frappe_login_context
from frappe.www.login import sanitize_redirect

from school_management.api import _school_info

no_cache = True


def get_context(context):
	frappe_login_context(context)  # raises Redirect when already logged in
	context.school = _school_info()
	context.redirect_to = sanitize_redirect(frappe.local.request.args.get("redirect-to")) or ""
	context.title = _("Login") + " · " + (context.school.school_name or "")
	context.no_header = True
	context.no_breadcrumbs = True
	context.show_sidebar = False
	return context
