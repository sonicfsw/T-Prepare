import { createRouter, createWebHistory } from "vue-router";
import { audit, getSession, isAuthenticated } from "@/services/security";

import HomePage from "@/pages/index.vue";

const routes = [
  {
    path: "/",
    name: "home",
    component: HomePage,
  },
  {
    path: "/personalaccount",
    name: "personalaccount",
    component: () => import("@/pages/PersonalAccount.vue"),
    meta: { requiresAuth: true },
  },
  {
    path: "/contacts",
    name: "contacts",
    component: () => import("@/pages/contacts.vue"),
  },
  {
    path: "/registration",
    name: "registration",
    component: () => import("@/pages/Registration.vue"),
  },
  {
    path: "/oauth/callback",
    name: "oauthCallback",
    component: () => import("@/pages/OAuthCallback.vue"),
  },
  {
    path: "/exam",
    name: "exam",
    component: () => import("@/pages/exam.vue"),
    meta: { requiresAuth: true },
  },
  {
    path: "/admin",
    name: "admin",
    component: () => import("@/pages/AdminPanel.vue"),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
});

router.beforeEach((to) => {
  if (to.meta.requiresAuth && !isAuthenticated()) {
    audit("access.denied", { path: to.fullPath });
    return { name: "home", query: { auth: "required" } };
  }
  if (to.meta.requiresAdmin && getSession()?.role !== "admin") {
    audit("access.denied_admin_page", { path: to.fullPath });
    return { name: "personalaccount" };
  }
});

export default router;
