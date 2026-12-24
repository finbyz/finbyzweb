# Copyright (c) 2023, Finbyz Tech Pvt Ltd and contributors
# For license information, please see license.txt

"""Logins of SEO sites. The password is a Password field: encrypted in __Auth, only stars in the table.
Same idea as Project Password in the finbyz app."""

import frappe
from frappe import _
from frappe.model.document import Document


class SEOSitesPassword(Document):
	def validate(self):
		# a copied record or an import brings the stars but not the password; saving that would hold nothing
		if self.password and self.is_dummy_password(self.password) and not has_saved_password(self.name):
			frappe.throw(_("Please type the password. A copy does not carry it."))


def has_saved_password(name):
	return bool(
		name
		and frappe.db.get_value(
			"__Auth",
			{"doctype": "SEO Sites Password", "name": name, "fieldname": "password", "encrypted": 1},
			"name",
			order_by=None,  # __Auth has no creation column
		)
	)


@frappe.whitelist(methods=["POST"])
def view_password(name: str) -> str:
	"""The password of one record, for the eye button. Every view is written to the Access Log, without the value."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in."), frappe.PermissionError)
	doc = frappe.get_doc("SEO Sites Password", name)
	doc.check_permission("read")
	if not doc.password:
		frappe.throw(_("No password is saved here."))
	# before reading it: no log, no password
	frappe.get_doc(
		{
			"doctype": "Access Log",
			"user": frappe.session.user,
			"timestamp": frappe.utils.now(),
			"export_from": doc.doctype,
			"reference_document": doc.name,
			"method": "View Password",
			"filters": "Password",
		}
	).insert(ignore_permissions=True)
	return doc.get_password("password")
