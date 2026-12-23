/** Register the service worker that makes /bb-reports installable as an app.
 *  Served by Frappe (bb_report_manager/pwa), so only in the built app, not the Vite dev server. */
export function registerServiceWorker(): void {
	if (!import.meta.env.PROD || !("serviceWorker" in navigator)) return
	window.addEventListener("load", () => {
		navigator.serviceWorker.register("/bb-reports-sw.js", { scope: "/bb-reports" }).catch((err) => {
			console.warn("BB Reports: service worker registration failed", err)
		})
	})
}
