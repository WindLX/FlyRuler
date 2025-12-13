import { createApp } from "vue";
import { createPinia } from "pinia";
import "./style.css";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/controls/dist/style.css";
import App from "./App.vue";

const pinia = createPinia();
createApp(App).use(pinia).mount("#app");
