// Kill switch for the old cache-first service worker of the website that used to run here.
// That worker answered every ERP page and file from its own copy first and kept growing
// (1.4 GB in one browser, private files included), so pages opened slowly and showed the
// version before a deploy. Browsers fetch /sw.js again when they open a page: this version
// deletes the old copies and removes itself. It has no fetch handler. Open tabs are not
// reloaded, because a form there may hold unsaved changes.
self.addEventListener("install", function () {
	self.skipWaiting();
});

self.addEventListener("activate", function (event) {
	event.waitUntil(
		(async function () {
			const keys = await caches.keys();
			// only this worker's own caches: HR's mobile app keeps its own
			await Promise.all(keys.filter((key) => key.startsWith("frappe-cache-")).map((key) => caches.delete(key)));
			await self.registration.unregister();
		})()
	);
});
