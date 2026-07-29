/*
 * main.js
 * Shared JavaScript logic used across every page:
 * - Toggling the sidebar open/closed on mobile devices.
 * - Generic modal open/close helper functions used by compliance.js and calendar.js.
 */

document.addEventListener("DOMContentLoaded", function () {
  const hamburger = document.getElementById("hamburgerBtn");
  const sidebar = document.getElementById("sidebar");

  if (hamburger && sidebar) {
    hamburger.addEventListener("click", function () {
      sidebar.classList.toggle("open");
    });

    // Close sidebar when clicking outside of it (mobile UX improvement)
    document.addEventListener("click", function (event) {
      const isClickInsideSidebar = sidebar.contains(event.target);
      const isClickOnHamburger = hamburger.contains(event.target);
      if (!isClickInsideSidebar && !isClickOnHamburger && sidebar.classList.contains("open")) {
        sidebar.classList.remove("open");
      }
    });
  }
});

/* Generic helpers to open/close any modal by its element id. Used on
   compliance.html (add/edit forms) and calendar.html (day detail popup). */
function openModal(id) {
  document.getElementById(id).classList.add("open");
}
function closeModal(id) {
  document.getElementById(id).classList.remove("open");
}
