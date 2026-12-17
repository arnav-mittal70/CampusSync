document.addEventListener("DOMContentLoaded", () => {
  // 1. Theme (Light / Dark) persistence & Chart.js defaults
  const htmlEl = document.documentElement;
  const savedTheme = localStorage.getItem("campussync_theme") || "light";
  applyTheme(savedTheme);

  document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const current = htmlEl.getAttribute("data-bs-theme") || "light";
      const next = current === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("campussync_theme", next);
    });
  });

  function applyTheme(theme) {
    htmlEl.setAttribute("data-bs-theme", theme);
    document.querySelectorAll("[data-theme-icon]").forEach((icon) => {
      icon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    });
    if (typeof Chart !== "undefined") {
      const isDark = theme === "dark";
      Chart.defaults.color = isDark ? "#94a3b8" : "#64748b";
      Chart.defaults.borderColor = isDark ? "rgba(255,255,255,0.08)" : "rgba(15,23,42,0.08)";
      Chart.defaults.font.family = "'Inter', sans-serif";
      Object.values(Chart.instances || {}).forEach((chart) => chart.update());
    }
  }

  // 2. Mobile Sidebar Toggle
  const sidebar = document.getElementById("csSidebar");
  const backdrop = document.getElementById("csSidebarBackdrop");
  document.querySelectorAll("[data-sidebar-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (sidebar) sidebar.classList.toggle("show");
      if (backdrop) backdrop.classList.toggle("d-none");
    });
  });
  if (backdrop) {
    backdrop.addEventListener("click", () => {
      sidebar?.classList.remove("show");
      backdrop.classList.add("d-none");
    });
  }

  // 3. Auto-show Bootstrap Toasts from Flask Flash messages
  document.querySelectorAll(".toast").forEach((toastEl) => {
    const toast = new bootstrap.Toast(toastEl, { delay: 4500 });
    toast.show();
  });

  // 4. Button loading state on form submit
  document.querySelectorAll("form[data-loading]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      if (btn && !btn.disabled) {
        btn.disabled = true;
        btn.dataset.originalHtml = btn.innerHTML;
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status"></span>Processing...`;
      }
    });
  });

  // 5. Password visibility toggle
  document.querySelectorAll("[data-pw-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-pw-toggle");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isPassword = input.type === "password";
      input.type = isPassword ? "text" : "password";
      const icon = btn.querySelector("i");
      if (icon) {
        icon.className = isPassword ? "bi bi-eye-slash" : "bi bi-eye";
      }
      btn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
    });
  });

  // 6. Lightweight client-side table search filter
  document.querySelectorAll("[data-table-filter]").forEach((input) => {
    const tableSelector = input.getAttribute("data-table-filter");
    const table = document.querySelector(tableSelector);
    if (!table) return;
    input.addEventListener("input", () => {
      const q = input.value.trim().toLowerCase();
      table.querySelectorAll("tbody tr").forEach((row) => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(q) ? "" : "none";
      });
    });
  });
});

function copyText(text, label = "Link copied!") {
  navigator.clipboard.writeText(text).then(() => {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const el = document.createElement("div");
    el.className = "toast align-items-center text-bg-primary border-0 shadow";
    el.setAttribute("role", "alert");
    el.innerHTML = `<div class="d-flex"><div class="toast-body fw-medium"><i class="bi bi-check-circle me-2"></i>${label}</div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
    container.appendChild(el);
    new bootstrap.Toast(el, { delay: 2500 }).show();
  });
}
