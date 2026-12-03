# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt
"""Idempotent setup: roles, workflows, default masters, settings and notifications."""

import frappe
from frappe import _

STAFF_ROLES = [
	"School Admin",
	"Principal",
	"Admission Officer",
	"School Accountant",
	"Teacher",
	"Class Teacher",
	"Librarian",
	"Transport Manager",
]
PORTAL_ROLES = ["Guardian", "Student"]


def after_install():
	after_migrate()
	frappe.db.commit()


def after_migrate():
	create_roles()
	create_workflows()
	create_default_masters()
	set_default_settings()
	create_notifications()


# ---------------------------------------------------------------- roles
def create_roles():
	for role in STAFF_ROLES + PORTAL_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 0 if role in PORTAL_ROLES else 1}).insert(
				ignore_permissions=True
			)


# ---------------------------------------------------------------- workflows
def _ensure_state(name, style=""):
	if not frappe.db.exists("Workflow State", name):
		frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": name, "style": style}).insert(
			ignore_permissions=True
		)


def _ensure_action(name):
	if not frappe.db.exists("Workflow Action Master", name):
		frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": name}).insert(ignore_permissions=True)


def _make_workflow(name, doctype, field, states, transitions):
	if frappe.db.exists("Workflow", name):
		return
	for state, style, _roles in states:
		_ensure_state(state, style)
	for t in transitions:
		_ensure_action(t[1])
	wf = frappe.get_doc(
		{
			"doctype": "Workflow",
			"workflow_name": name,
			"document_type": doctype,
			"workflow_state_field": field,
			"is_active": 1,
			"send_email_alert": 0,
			"override_status": 1,
		}
	)
	for state, _style, role in states:
		wf.append("states", {"state": state, "doc_status": "0", "allow_edit": role})
	for state, action, next_state, role, *cond in transitions:
		wf.append(
			"transitions",
			{
				"state": state,
				"action": action,
				"next_state": next_state,
				"allowed": role,
				"allow_self_approval": 1,
				"condition": cond[0] if cond else None,
			},
		)
	wf.insert(ignore_permissions=True)


def create_workflows():
	_make_workflow(
		"Student Admission Workflow",
		"Student Admission",
		"status",
		[
			("Draft", "", "Admission Officer"),
			("Submitted", "Primary", "Admission Officer"),
			("Under Review", "Warning", "Principal"),
			("Approved", "Success", "Admission Officer"),
			("Rejected", "Danger", "Principal"),
			("Waitlisted", "Info", "Principal"),
			("Enrolled", "Success", "School Admin"),
		],
		[
			("Draft", "Submit", "Submitted", "Admission Officer"),
			("Draft", "Submit", "Submitted", "School Admin"),
			("Submitted", "Start Review", "Under Review", "Admission Officer"),
			("Submitted", "Start Review", "Under Review", "Principal"),
			("Submitted", "Start Review", "Under Review", "School Admin"),
			("Under Review", "Approve", "Approved", "Principal"),
			("Under Review", "Approve", "Approved", "School Admin"),
			("Under Review", "Reject", "Rejected", "Principal"),
			("Under Review", "Reject", "Rejected", "School Admin"),
			("Under Review", "Waitlist", "Waitlisted", "Principal"),
			("Under Review", "Waitlist", "Waitlisted", "School Admin"),
			("Waitlisted", "Approve", "Approved", "Principal"),
			("Waitlisted", "Approve", "Approved", "School Admin"),
			("Waitlisted", "Reject", "Rejected", "Principal"),
			("Waitlisted", "Reject", "Rejected", "School Admin"),
			("Rejected", "Reopen", "Under Review", "Principal"),
			("Approved", "Enroll", "Enrolled", "Admission Officer", "doc.division"),
			("Approved", "Enroll", "Enrolled", "School Admin", "doc.division"),
		],
	)
	_make_workflow(
		"Exam Workflow",
		"Exam Schedule",
		"status",
		[
			("Scheduled", "", "School Admin"),
			("Marks Entry Open", "Primary", "School Admin"),
			("Marks Submitted", "Warning", "Principal"),
			("Reviewed", "Info", "Principal"),
			("Approved", "Success", "Principal"),
			("Published", "Success", "System Manager"),
		],
		[
			("Scheduled", "Open Marks Entry", "Marks Entry Open", "School Admin"),
			("Scheduled", "Open Marks Entry", "Marks Entry Open", "Principal"),
			("Scheduled", "Open Marks Entry", "Marks Entry Open", "Class Teacher"),
			("Marks Entry Open", "Submit Marks", "Marks Submitted", "Class Teacher"),
			("Marks Entry Open", "Submit Marks", "Marks Submitted", "School Admin"),
			("Marks Entry Open", "Submit Marks", "Marks Submitted", "Principal"),
			("Marks Submitted", "Review", "Reviewed", "Principal"),
			("Marks Submitted", "Review", "Reviewed", "School Admin"),
			("Marks Submitted", "Reopen Marks Entry", "Marks Entry Open", "Principal"),
			("Reviewed", "Approve", "Approved", "Principal"),
			("Reviewed", "Send Back", "Marks Submitted", "Principal"),
			("Approved", "Publish", "Published", "Principal"),
			("Approved", "Publish", "Published", "School Admin"),
		],
	)


# ---------------------------------------------------------------- masters
def _insert_if_missing(doctype, name, values):
	if not frappe.db.exists(doctype, name):
		frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)


def create_default_masters():
	_insert_if_missing(
		"Grading Scale",
		"Standard Grading",
		{
			"grading_scale_name": "Standard Grading",
			"description": "Default 9-point scale (edit to match your board)",
			"grade_bands": [
				{"grade": "A1", "minimum_percentage": 91, "maximum_percentage": 100, "grade_point": 10, "is_pass": 1},
				{"grade": "A2", "minimum_percentage": 81, "maximum_percentage": 90.99, "grade_point": 9, "is_pass": 1},
				{"grade": "B1", "minimum_percentage": 71, "maximum_percentage": 80.99, "grade_point": 8, "is_pass": 1},
				{"grade": "B2", "minimum_percentage": 61, "maximum_percentage": 70.99, "grade_point": 7, "is_pass": 1},
				{"grade": "C1", "minimum_percentage": 51, "maximum_percentage": 60.99, "grade_point": 6, "is_pass": 1},
				{"grade": "C2", "minimum_percentage": 41, "maximum_percentage": 50.99, "grade_point": 5, "is_pass": 1},
				{"grade": "D", "minimum_percentage": 33, "maximum_percentage": 40.99, "grade_point": 4, "is_pass": 1},
				{"grade": "E", "minimum_percentage": 0, "maximum_percentage": 32.99, "grade_point": 0, "is_pass": 0},
			],
		},
	)
	for name, mandatory in (
		("Birth Certificate", 1),
		("Photograph", 0),
		("Address Proof", 0),
		("Previous School Record / TC", 0),
		("Aadhaar Card", 0),
	):
		_insert_if_missing("School Document Type", name, {"document_type_name": name, "mandatory_for_admission": mandatory})
	for name, transport in (
		("Tuition Fee", 0),
		("Admission Fee", 0),
		("Exam Fee", 0),
		("Transport Fee", 1),
		("Library Fine", 0),
		("Late Fee", 0),
	):
		_insert_if_missing("Fee Category", name, {"category_name": name, "is_transport_fee": transport})
	for name, cat, weight in (("Unit Test", "Unit Test", 10), ("Half Yearly", "Term", 30), ("Annual", "Final", 60)):
		_insert_if_missing("Examination Type", name, {"exam_type_name": name, "category": cat, "weightage": weight})
	for name in ("Morning", "Afternoon"):
		_insert_if_missing("Attendance Session", name, {"session_name": name})


def set_default_settings():
	settings = frappe.get_single("School Settings")
	changed = False
	for df in settings.meta.fields:
		if df.default and settings.get(df.fieldname) in (None, "") and df.fieldtype not in ("Section Break", "Column Break"):
			settings.set(df.fieldname, df.default)
			changed = True
	if not settings.default_grading_scale and frappe.db.exists("Grading Scale", "Standard Grading"):
		settings.default_grading_scale = "Standard Grading"
		changed = True
	if not settings.library_fine_fee_category and frappe.db.exists("Fee Category", "Library Fine"):
		settings.library_fine_fee_category = "Library Fine"
		changed = True
	if not settings.late_fee_category and frappe.db.exists("Fee Category", "Late Fee"):
		settings.late_fee_category = "Late Fee"
		changed = True
	if changed:
		settings.flags.ignore_mandatory = True
		settings.flags.ignore_permissions = True
		settings.save()


# ---------------------------------------------------------------- notifications
def create_notifications():
	"""Event-based e-mail templates. Created disabled-safe & editable by the school (not standard)."""
	notifications = [
		{
			"name": "Admission Submitted",
			"document_type": "Student Admission",
			"event": "Value Change",
			"value_changed": "status",
			"condition": "doc.status == 'Submitted'",
			"subject": "New admission application {{ doc.name }} requires review",
			"message": "<p>Application <b>{{ doc.name }}</b> for <b>{{ doc.applicant_name }}</b> "
			"(Class {{ doc.applying_for_class }}, {{ doc.academic_year }}) has been submitted and needs review.</p>",
			"recipients": [{"receiver_by_role": "Admission Officer"}, {"receiver_by_role": "Principal"}],
		},
		{
			"name": "Admission Decision",
			"document_type": "Student Admission",
			"event": "Value Change",
			"value_changed": "status",
			"condition": "doc.status in ('Approved', 'Rejected', 'Waitlisted')",
			"subject": "Admission application {{ doc.name }}: {{ doc.status }}",
			"message": "<p>Dear Parent,</p><p>The admission application for <b>{{ doc.applicant_name }}</b> "
			"(Class {{ doc.applying_for_class }}) is now <b>{{ doc.status }}</b>.</p>"
			"{% if doc.decision_remarks %}<p>{{ doc.decision_remarks }}</p>{% endif %}"
			"{% if doc.status == 'Approved' %}<p>Please visit the school office to complete the enrollment formalities.</p>{% endif %}",
			"recipients": [{"receiver_by_document_field": "email,guardians"}, {"receiver_by_document_field": "email"}],
		},
	]
	for n in notifications:
		if frappe.db.exists("Notification", n["name"]):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Notification",
				"name": n["name"],
				"subject": n["subject"],
				"document_type": n["document_type"],
				"event": n["event"],
				"value_changed": n.get("value_changed"),
				"condition": n.get("condition"),
				"channel": "Email",
				"message": n["message"],
				"recipients": n["recipients"],
				"enabled": 1,
				"is_standard": 0,
			}
		)
		doc.insert(ignore_permissions=True)
