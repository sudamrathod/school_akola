# Copyright (c) 2026, School Management Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from school_management.library.doctype.book.book import update_book_counts


class BookCopy(Document):
	def validate(self):
		previous = self.get_doc_before_save()
		if previous and previous.status == "Issued" and self.status != "Issued" and not self.flags.from_library:
			frappe.throw(_("Copy is issued. Record a Book Return instead of changing the status."))
		if self.status == "Issued" and not self.flags.from_library and (not previous or previous.status != "Issued"):
			frappe.throw(_("Use Book Issue to issue a copy"))

	def on_update(self):
		update_book_counts(self.book)

	def on_trash(self):
		if self.status == "Issued":
			frappe.throw(_("Issued copies cannot be deleted"))

	def after_delete(self):
		update_book_counts(self.book)


def set_copy_status(copy, status):
	doc = frappe.get_doc("Book Copy", copy)
	doc.status = status
	doc.flags.from_library = True
	doc.flags.ignore_permissions = True
	doc.save()
