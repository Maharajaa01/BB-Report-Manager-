import { createApp } from "vue"

import App from "./App.vue"
import { registerServiceWorker } from "./pwa"
import { router } from "./router"
import "./style.css"

const app = createApp(App).use(router)
router.isReady().then(() => app.mount("#app"))
registerServiceWorker()
