import "./styles/styles.less";

import { createApp } from "vue";

import App from "./App.vue";
import router from "./router";

import global from "./global";

const app = createApp(App);

Object.keys(global).forEach((method) => {
  app.config.globalProperties[method] = global[method];
})

app.use(router);

router.isReady().then(() => app.mount("#app"));
