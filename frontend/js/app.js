import { initDashboard } from "./dashboard.js";
import { initSigning } from "./signing.js";
import { initVerification } from "./verification.js";
import { initHistory } from "./history.js";
import { initKeys } from "./keys.js";
import { initReports } from "./reports.js";
import { navigateTo, showToast } from "./ui.js";
import { state } from "./state.js";

export { state, navigateTo, showToast };

function initTheme() {
  const stored = localStorage.getItem("signsecure-theme");
  const initial = stored === "dark" || stored === "light" ? stored : (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  setTheme(initial);
  document.getElementById("theme-toggle").addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("signsecure-theme", theme);
  document.getElementById("theme-icon").textContent = theme === "dark" ? "☼" : "☾";
  document.getElementById("theme-toggle").setAttribute("aria-label", `Switch to ${theme === "dark" ? "light" : "dark"} theme`);
}

function initNavigation() {
  document.addEventListener("click", (event) => {
    const pageButton = event.target.closest("[data-page]");
    if (pageButton) { navigateTo(pageButton.dataset.page); return; }
    const pageLink = event.target.closest("[data-page-link]");
    if (pageLink) { event.preventDefault(); navigateTo(pageLink.dataset.pageLink); }
  });
  const menu = document.getElementById("mobile-menu");
  menu.addEventListener("click", () => {
    const open = document.getElementById("sidebar").classList.toggle("open");
    menu.setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") document.getElementById("sidebar").classList.remove("open");
  });
}

function initDate() {
  document.getElementById("today-label").textContent = new Date().toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric", year: "numeric" });
}

document.addEventListener("DOMContentLoaded", () => {
   initTheme(); initNavigation(); initDate(); initDashboard(); initSigning(); initVerification(); initHistory(); initKeys(); initReports();
});
