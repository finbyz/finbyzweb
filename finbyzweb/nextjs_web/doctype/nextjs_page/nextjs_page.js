// Copyright (c) 2026, Finbyz Tech Pvt Ltd and contributors
// For license information, please see license.txt

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const SITE_URL = "https://finbyz.tech";


// ---------------------------------------------------------------------------
// Main form events
// ---------------------------------------------------------------------------

frappe.ui.form.on("NextJS Page", {

    parent_nextjs_page(frm) {
        // Guard: circular reference
        if (frm.doc.parent_nextjs_page === frm.doc.name) {
            frappe.msgprint(__("A page cannot be its own parent."));
            frm.set_value("parent_nextjs_page", null);
            return;
        }

        const current_slug = (frm.doc.route || "")
            .replace(/^\/+|\/+$/g, "")
            .split("/")
            .pop();

        if (!current_slug) {
            frappe.msgprint(__("Please set a route or page name before assigning a parent."));
            frm.set_value("parent_nextjs_page", null);
            return;
        }

        if (!frm.doc.parent_nextjs_page) {
            // Parent removed → revert to bare slug
            frm.set_value("route", `/${current_slug}`);
            frm.set_value("actual_route", `/${current_slug}`);
            return;
        }

        frappe.db
            .get_value("NextJS Page", frm.doc.parent_nextjs_page, "route")
            .then(r => {
                const parent_route = r.message && r.message.route;
                if (!parent_route) {
                    frappe.msgprint(__("Could not fetch parent route. Please check the parent page."));
                    frm.set_value("parent_nextjs_page", null);
                    return;
                }

                const new_route = `/${parent_route.replace(/^\/+|\/+$/g, "")}/${current_slug}`;
                const old_route = frm.doc.route || "/";

                const apply = () => {
                    frm.set_value("route", new_route);
                    frm.set_value("actual_route", new_route);
                };

                if (frm.is_new()) {
                    apply();
                } else {
                    frappe.confirm(
                        __(`Are you sure you want to change the parent?<br><br>
                            <b>Current Route:</b> ${old_route}<br>
                            <b>New Route:</b> ${new_route}<br><br>
                            This will update the page route.`),
                        apply,
                        () => frm.set_value("parent_nextjs_page", null)
                    );
                }
            })
            .catch(() => {
                frappe.msgprint(__("Error fetching parent route. Please try again."));
                frm.set_value("parent_nextjs_page", null);
            });
    },

    title(frm) {
        if (frm.doc.title && (!frm.doc.route || frm.doc.route === "/")) {
            const slug = frappe.scrub(frm.doc.title).replace(/_/g, "-");
            frm.set_value("route", "/" + slug);
            frm.set_value("actual_route", "/" + slug);
        }
    },

    refresh(frm) {
        // ── Web link ──────────────────────────────────────────────────────────
        if (frm.doc.route && frm.doc.is_published) {
            const route = frm.doc.route.replace(/^\/+/, "");
            frm.add_web_link(`${SITE_URL}/${route}`, __("See on Website"));
        }
    }
});
