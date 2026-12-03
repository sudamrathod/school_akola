# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Book(Document):
	def validate(self):
		if self.isbn:
			self.isbn = self.isbn.replace("-", "").replace(" ", "")
			if len(self.isbn) not in (10, 13) or not self.isbn[:-1].isdigit():
				frappe.throw(_("ISBN must have 10 or 13 digits"))
			dup = frappe.db.get_value("Book", {"isbn": self.isbn, "name": ("!=", self.name)})
			if dup:
				frappe.throw(_("ISBN already exists in {0}").format(dup))


def update_book_counts(book):
	total = frappe.db.count("Book Copy", {"book": book, "status": ("!=", "Withdrawn")})
	available = frappe.db.count("Book Copy", {"book": book, "status": "Available"})
	frappe.db.set_value("Book", book, {"total_copies": total, "available_copies": available}, update_modified=False)
