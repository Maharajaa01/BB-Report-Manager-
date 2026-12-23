"""Progressive Web App support for the /bb-reports dashboard.

A service worker can only control pages at or below its own URL, so it cannot live under
/assets/ (where the Vite build is served). Frappe's www folder refuses to serve .js files, so
this page renderer (registered in hooks.page_renderer) serves sw.js at /bb-reports-sw.js.
"""

from pathlib import Path

from werkzeug.wrappers import Response

from frappe.website.page_renderers.base_renderer import BaseRenderer

SW_ROUTE = "bb-reports-sw.js"
SW_FILE = Path(__file__).with_name("sw.js")


class ServiceWorkerPage(BaseRenderer):
	def can_render(self):
		return self.path == SW_ROUTE

	def render(self):
		response = Response(SW_FILE.read_bytes(), mimetype="application/javascript")
		# Browsers re-check the worker on navigation; never let a proxy pin an old one.
		response.headers["Cache-Control"] = "no-cache, max-age=0"
		return response
