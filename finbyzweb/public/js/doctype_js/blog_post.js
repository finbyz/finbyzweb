frappe.ui.form.on('Blog Post', {
    refresh: function(frm) {
        if (frm.doc.published && !frm.is_new()) {

            // --------------------------------------------
            // Generate Related Content Button
            // --------------------------------------------
            frm.add_custom_button(__('Fetch Related Links'), function() {
                frappe.call({
                    method: 'finbyzweb.fetch_related_links.generate_related_content',
                    args: {
                        doctype: 'Blog Post', // ✅ Changed from Web Page to Blog Post
                        docname: frm.doc.name
                    },
                    freeze: true,
                    freeze_message: __('Generating related links...'),
                    callback: function(r) {
                        if (r.message && r.message.success) {
                            frappe.show_alert({
                                message: __('Related links generated successfully!'),
                                indicator: 'green'
                            }, 5);
                            frm.reload_doc();
                        }
                    }
                });
            }, __('AI Tools')); // ✅ Same group as FAQs
        }
    }
});
