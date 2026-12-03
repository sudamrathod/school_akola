# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, today

from school_management.utils import notify_guardians

FAR = "9999-12-31"


class TransportAssignment(Document):
	def validate(self):
		enr = frappe.db.get_value("Student Enrollment", self.enrollment, ["student", "status", "academic_year"], as_dict=True)
		if enr.student != self.student:
			frappe.throw(_("Enrollment does not belong to the student"))
		if self.docstatus == 0 and enr.status != "Active":
			frappe.throw(_("Enrollment {0} is not active").format(self.enrollment))
		self.academic_year = enr.academic_year
		if self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("End Date cannot be before Start Date"))
		stop = frappe.db.get_value("Transport Stop", {"parent": self.route, "stop_name": self.stop},
			["pickup_time", "drop_time", "fee_amount"], as_dict=True)
		if not stop:
			frappe.throw(_("Stop {0} is not on route {1}").format(self.stop, self.route))
		self.pickup_time, self.drop_time, self.annual_fee = stop.pickup_time, stop.drop_time, stop.fee_amount
		route = frappe.db.get_value("Transport Route", self.route, ["is_active", "vehicle"], as_dict=True)
		if not route.is_active:
			frappe.throw(_("Route {0} is inactive").format(self.route))
		if self.docstatus == 0:
			self.validate_overlap()
			self.validate_capacity(route.vehicle)

	def overlapping(self, extra):
		cond = """docstatus = 1 and status = 'Active' and name != %(name)s and start_date <= %(end)s
			and ifnull(end_date, %(far)s) >= %(start)s"""
		values = {"name": self.name or "", "start": self.start_date, "end": self.end_date or FAR, "far": FAR}
		for k, v in extra.items():
			cond += f" and {k} = %({k})s"
			values[k] = v
		return frappe.db.sql(f"select name from `tabTransport Assignment` where {cond}", values, pluck=True)

	def validate_overlap(self):
		dup = self.overlapping({"student": self.student})
		if dup:
			frappe.throw(_("Student already has an active transport assignment {0} for this period").format(dup[0]))

	def validate_capacity(self, vehicle):
		capacity = cint(frappe.db.get_value("School Vehicle", vehicle, "capacity"))
		used = len(self.overlapping({"route": self.route}))
		if capacity and used >= capacity:
			frappe.throw(_("Vehicle {0} on route {1} is full ({2}/{3})").format(vehicle, self.route, used, capacity),
				title=_("Capacity Reached"))

	def on_submit(self):
		self.notify(_("Transport assigned"))

	def on_cancel(self):
		self.db_set("status", "Ended")
		self.notify(_("Transport assignment cancelled"))

	@frappe.whitelist()
	def end_assignment(self, end_date=None):
		self.check_permission("write")
		self.db_set({"end_date": end_date or today(), "status": "Ended"})
		self.notify(_("Transport assignment ended"))

	def notify(self, title):
		notify_guardians(self.student, _("{0}: {1}").format(title, self.student_name),
			_("Route: <b>{0}</b><br>Stop: <b>{1}</b><br>Pickup: {2} &nbsp; Drop: {3}<br>From {4}").format(
				self.route, self.stop, self.pickup_time or "-", self.drop_time or "-", frappe.format(self.start_date, "Date")),
			self.doctype, self.name)
