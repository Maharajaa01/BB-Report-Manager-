import { createApp } from "vue"

import App from "./App.vue"
import { installNetGuard } from "./lib/keep-alive"
import { registerServiceWorker } from "./pwa"
import { router } from "./router"
import "./style.css"

installNetGuard()

const app = createApp(App).use(router)
router.isReady().then(() => app.mount("#app"))
registerServiceWorker()
