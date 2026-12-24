// Copyright (c) 2023, Finbyz Tech Pvt Ltd and contributors
// For license information, please see license.txt

// The password is stored encrypted, the form only holds stars. The eye asks the server for it, shows it in a
// small window and logs who looked. The value is never put into the form.

const SEO_PWD_SHOW_SECONDS = 60;
const seo_pwd_is_saved = (value) => /^\*+$/.test(value || "");

function seo_pwd_view(frm) {
	frappe
		.xcall("finbyzweb.finbyzweb.doctype.seo_sites_password.seo_sites_password.view_password", { name: frm.doc.name })
		.then((password) => {
			const dialog = new frappe.ui.Dialog({
				title: frappe.utils.escape_html(`${__("Password")}: ${frm.doc.website_name || frm.doc.name}`),
				fields: [{ fieldtype: "HTML", fieldname: "value" }],
				primary_action_label: __("Copy"),
				primary_action() {
					frappe.utils.copy_to_clipboard(password);
					dialog.hide();
				},
			});
			$("<div>")
				.css({ "font-family": "monospace", "font-size": "15px", "user-select": "all", "white-space": "pre-wrap", "overflow-wrap": "anywhere" })
				.text(password)
				.appendTo(dialog.fields_dict.value.$wrapper);
			const timer = setTimeout(() => dialog.hide(), SEO_PWD_SHOW_SECONDS * 1000);
			dialog.onhide = () => {
				clearTimeout(timer);
				password = null;
				dialog.$wrapper.remove();
			};
			dialog.show();
		});
}

function seo_pwd_eye(frm) {
	const control = frm.fields_dict.password;
	if (!control || !control.$input || control.seo_eye) return;
	control.disable_password_checks?.(); // these are site logins, not ours to grade
	control.seo_eye = $(`<div class="toggle-password" title="${__("View password")}">${frappe.utils.icon("eye", "sm")}</div>`);
	control.toggle_password.replaceWith(control.seo_eye);
	control.toggle_password = $(); // core hides its own eye as soon as the field holds stars
	control.seo_eye.on("click", (e) => {
		e.stopPropagation();
		const value = control.$input.val();
		if (seo_pwd_is_saved(value)) {
			seo_pwd_view(frm);
		} else if (value) {
			control.$input.attr("type", control.$input.attr("type") === "password" ? "text" : "password");
		} else {
			frappe.show_alert(__("No password is saved here."));
		}
	});
}

frappe.ui.form.on("SEO Sites Password", {
	setup: seo_pwd_eye,
	refresh: seo_pwd_eye,
});
