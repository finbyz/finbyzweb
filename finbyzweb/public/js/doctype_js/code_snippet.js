frappe.ui.form.on('Code Snippet', {
    refresh: function (frm) {
        if (frm.doc.published) {
            frm.add_custom_button(__('View Published Page'), async function () {
                let resp = await frappe.db.get_value('NextJS Page', frm.doc.nextjs_page, 'actual_route');
                let route_url = 'https://finbyz.tech/' + resp.message.actual_route;
                window.open(route_url, '_blank');
            });
        }
    }
});