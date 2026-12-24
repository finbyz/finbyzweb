"""SEO Sites Password: password from a plain Data field to an encrypted Password field.

The passwords do not change. Each one is encrypted, read back and compared with the original first; only when all
match are the plain values replaced by stars, in one transaction. Old plain values in the change history are
blanked too. Safe to run again. Prints counts, never a value.

Back to plain (then put the old code back):
bench --site <site> execute finbyzweb.finbyzweb.patches.encrypt_seo_sites_passwords.undo
"""

import json

import frappe
from frappe.utils.password import get_decrypted_password, set_encrypted_password

DT = "SEO Sites Password"
STARS = "*" * 10


def execute():
	if not frappe.conf.get("encryption_key"):
		frappe.throw("No encryption_key in site_config.json, nothing changed.")
	frappe.reload_doc("finbyzweb", "doctype", "seo_sites_password", force=True)
	encrypt()
	blank_history()


def is_stars(value):
	return set(str(value)) == {"*"}


def saved(name):
	return get_decrypted_password(DT, name, "password", raise_exception=False)


def rows(names=None):
	cond, args = (" and name in %s", (tuple(names),)) if names else ("", ())
	return frappe.db.sql(f"select name, password from `tab{DT}` where ifnull(password, '') != ''{cond} for update", args)


def encrypt(names=None):
	found = rows(names)
	plain = [(n, v) for n, v in found if not is_stars(v)]
	lost = sum(1 for n, v in found if is_stars(v) and saved(n) is None)
	if lost:
		print(f"  {lost} records hold stars but no encrypted password: check these by hand")
	bad = 0
	for name, value in plain:
		set_encrypted_password(DT, name, value, "password")
		bad += saved(name) != value
	if bad:
		frappe.db.rollback()
		frappe.throw(f"{bad} of {len(plain)} passwords did not read back the same. Nothing was changed.")
	for name, _value in plain:
		# no save(): that would write a Version with the plain value and change "modified"
		frappe.db.sql(f"update `tab{DT}` set password = %s where name = %s", (STARS, name))
	print(f"  {len(plain)} passwords encrypted and compared, {len(found) - len(plain)} were already encrypted")


def blank_history(names=None):
	done = 0
	cond, args = (" and docname in %s", (DT, tuple(names))) if names else ("", (DT,))
	for name, data in frappe.db.sql(f"select name, data from tabVersion where ref_doctype = %s{cond}", args):
		data = json.loads(data)
		hit = False
		for change in data.get("changed") or []:
			if change[0] != "password":
				continue
			for i in (1, 2):
				if change[i] and not is_stars(change[i]):
					change[i], hit = STARS, True
		if hit:
			frappe.db.sql("update tabVersion set data = %s where name = %s", (frappe.as_json(data), name))
			done += 1
	print(f"  {done} history entries blanked")


def undo():
	"""Write the passwords back as plain text. The encrypted copies stay."""
	done = 0
	for name, value in rows():
		password = saved(name) if is_stars(value) else None
		if password:
			frappe.db.sql(f"update `tab{DT}` set password = %s where name = %s", (password, name))
			done += 1
	print(f"  {done} passwords written back as plain text")
