// Copyright (c) 2026, School Management Team and contributors

frappe.query_reports["Examination Result"] = {
	filters: [
		{ fieldname: "exam_schedule", label: __("Exam"), fieldtype: "Link", options: "Exam Schedule", reqd: 1 },
		{ fieldname: "division", label: __("Division"), fieldtype: "Link", options: "Division" },
		{ fieldname: "result_status", label: __("Result"), fieldtype: "Select", options: "\nPass\nFail\nAbsent" },
	],
};
