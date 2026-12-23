cur_frm.cscript.onload = function (frm) {
    this.frm.set_query("reference_name", "related_links", function (doc, cdt, cdn) {
        let d = locals[cdt][cdn];
        return {
            query: "finbyzweb.api.related_link_query",
            filters: {
                "reference_doctype": d.reference_doctype
            }
        };
    });
};
frappe.ui.form.on("Web Page", {
    before_load: function (frm) {
        var df = frappe.meta.get_docfield("Related Links", 'title', frm.doc.name);
        frm.refresh_fields();
    }
});
