/* BB Reports service worker, served at /bb-reports-sw.js by bb_report_manager.pwa.ServiceWorkerPage
   and registered with scope /bb-reports (see frontend/src/main.ts).

   - Built JS/CSS (content-hashed, so immutable): cache-first, so the app shell loads fast.
   - Pages: always from the network (they carry the session and CSRF token); offline page if that fails.
   - API calls and everything else: not touched, so report data is never served stale.

   Bump VERSION when this file's caching rules change; old caches are dropped on activate. */

const VERSION = "v1"
const ASSET_CACHE = `bb-reports-assets-${VERSION}`
const HASHED_ASSETS = "/assets/bb_report_manager/reports/assets/"

self.addEventListener("install", () => self.skipWaiting())

self.addEventListener("activate", (event) => {
	event.waitUntil(
		(async () => {
			const keys = await caches.keys()
			await Promise.all(
				keys.filter((k) => k.startsWith("bb-reports-") && k !== ASSET_CACHE).map((k) => caches.delete(k)),
			)
			await self.clients.claim()
		})(),
	)
})

self.addEventListener("fetch", (event) => {
	const req = event.request
	if (req.method !== "GET") return
	const url = new URL(req.url)
	if (url.origin !== self.location.origin) return

	if (url.pathname.startsWith(HASHED_ASSETS)) {
		event.respondWith(cacheFirst(req))
	} else if (req.mode === "navigate") {
		event.respondWith(fetch(req).catch(offlinePage))
	}
})

async function cacheFirst(req) {
	const cache = await caches.open(ASSET_CACHE)
	const hit = await cache.match(req)
	if (hit) return hit
	const res = await fetch(req)
	if (res.ok) cache.put(req, res.clone())
	return res
}

function offlinePage() {
	const html = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#2e3192">
<title>Offline · BB Reports</title>
<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f3f4f6;
font-family:Arial,Helvetica,sans-serif;color:#1d1d1f;text-align:center}main{padding:24px}
h1{color:#2e3192;font-size:20px}button{margin-top:12px;padding:8px 18px;border:0;border-radius:6px;
background:#2e3192;color:#fff;font-size:14px;cursor:pointer}</style></head>
<body><main><h1>You're offline</h1><p>BB Reports needs an internet connection to load the latest figures.</p>
<button onclick="location.reload()">Try again</button></main></body></html>`
	return new Response(html, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } })
}
