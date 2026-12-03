app_name = "school_management"
app_title = "School Management"
app_publisher = "School Management Team"
app_description = "School Management System (Nursery to Grade 12) on Frappe / ERPNext"
app_email = "admin@example.com"
app_license = "mit"
required_apps = ["frappe/erpnext"]
app_home = "/desk/school-management"
app_logo_url = "/assets/school_management/images/school-logo.svg"

add_to_apps_screen = [
	{
		"name": "school_management",
		"logo": "/assets/school_management/images/school-logo.svg",
		"title": "School",
		"route": "/desk/school-management",
		"has_permission": "school_management.api.check_app_permission",
	}
]

app_include_js = "/assets/school_management/js/school_management.js"
app_include_css = "/assets/school_management/css/school_management.css"
web_include_css = "/assets/school_management/css/school_portal.css"

# Installation / migration ----------------------------------------------------
after_install = "school_management.install.after_install"
after_migrate = "school_management.install.after_migrate"

# Portal ----------------------------------------------------------------------
website_route_rules = [
	{"from_route": "/school-portal", "to_route": "school_portal"},
	{"from_route": "/school-admission", "to_route": "school_admission"},
	{"from_route": "/student-registration", "to_route": "student_registration"},
]
role_home_page = {"Guardian": "school-portal", "Student": "school-portal"}
standard_portal_menu_items = [
	{"title": "School Portal", "route": "/school-portal", "role": "Guardian"},
	{"title": "School Portal", "route": "/school-portal", "role": "Student"},
]

# Record-level permissions ------------------------------------------------------
_SCOPED = [
	"Student",
	"Student Enrollment",
	"Fee Invoice",
	"Fee Payment",
	"Student Result",
	"Homework Submission",
	"Transport Assignment",
	"Book Issue",
	"Guardian",
	"Homework",
	"Student Attendance",
	"Student Assessment",
]
permission_query_conditions = {dt: "school_management.permissions.query_conditions" for dt in _SCOPED}
has_permission = {dt: "school_management.permissions.has_permission" for dt in _SCOPED}

# Scheduled jobs ----------------------------------------------------------------
scheduler_events = {
	"daily": [
		"school_management.tasks.update_overdue_invoices",
		"school_management.tasks.send_fee_reminders",
		"school_management.tasks.send_library_reminders",
		"school_management.tasks.send_vehicle_compliance_reminders",
	],
}

# Global search -------------------------------------------------------------------
global_search_doctypes = {
	"Default": [
		{"doctype": "Student", "index": 1},
		{"doctype": "Student Admission", "index": 2},
		{"doctype": "Guardian", "index": 3},
		{"doctype": "Teacher", "index": 4},
		{"doctype": "Fee Invoice", "index": 5},
		{"doctype": "Book", "index": 6},
	]
}

# Desk JS for list views --------------------------------------------------------
doctype_list_js = {
	"Fee Invoice": "public/js/fee_invoice_list.js",
	"Student Admission": "public/js/student_admission_list.js",
}

export_python_type_annotations = False
