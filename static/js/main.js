/* ============================================================
   IT Service Desk — Main JS
   Sidebar Toggle | Toast auto-show | Clickable rows | SLA
   ============================================================ */

document.addEventListener('DOMContentLoaded', function () {

    // ── 1. Sidebar Toggle (Desktop collapse) ──────────────────
    const sidebar      = document.getElementById('sidebar');
    const mainContent  = document.getElementById('mainContent');
    const toggleBtn    = document.getElementById('sidebarToggle');
    const mobileToggle = document.getElementById('mobileToggle');
    const overlay      = document.getElementById('sidebarOverlay');

    const COLLAPSED_KEY = 'sd_sidebar_collapsed';

    function setSidebarState(collapsed) {
        if (!sidebar) return;
        sidebar.classList.toggle('collapsed', collapsed);
        if (mainContent) mainContent.classList.toggle('collapsed', collapsed);
        localStorage.setItem(COLLAPSED_KEY, collapsed ? '1' : '0');
    }

    // Restore state
    if (sidebar) {
        const savedCollapsed = localStorage.getItem(COLLAPSED_KEY) === '1';
        setSidebarState(savedCollapsed);
    }

    if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
            const isCollapsed = sidebar.classList.contains('collapsed');
            setSidebarState(!isCollapsed);
        });
    }

    // Mobile sidebar
    if (mobileToggle) {
        mobileToggle.addEventListener('click', function () {
            sidebar.classList.toggle('mobile-open');
            overlay.classList.toggle('active');
        });
    }
    if (overlay) {
        overlay.addEventListener('click', function () {
            sidebar.classList.remove('mobile-open');
            overlay.classList.remove('active');
        });
    }

    // ── 2. Bootstrap Toast auto-init ──────────────────────────
    document.querySelectorAll('.toast').forEach(function (el) {
        const toast = new bootstrap.Toast(el, { delay: 4500 });
        toast.show();
    });

    // ── 3. Clickable table rows ───────────────────────────────
    document.querySelectorAll('.clickable-row[data-href]').forEach(function (row) {
        row.addEventListener('click', function (e) {
            // Ignore clicks on links/buttons inside the row
            if (e.target.closest('a, button, input, select')) return;
            window.location.href = this.dataset.href;
        });
    });

    // ── 4. SLA Progress Bar calculation ──────────────────────
    // The SLA progress bar in ticket detail should show
    // remaining time percentage (from creation to deadline)
    const slaBar = document.getElementById('sla-progress');
    if (slaBar) {
        // The percentage is set server-side via inline style width,
        // so we just cap it at 100
        const w = parseFloat(slaBar.style.width);
        if (w > 100) slaBar.style.width = '100%';
        if (w === 0)  slaBar.style.width = '2%'; // show a tiny sliver
    }

    // ── 5. Filter form — auto-submit on select change ─────────
    ['filter-status', 'filter-priority', 'filter-category'].forEach(function (id) {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('change', function () {
                document.getElementById('filter-form').submit();
            });
        }
    });

    // ── 6. Search debounce (live filter) ─────────────────────
    const searchInput = document.getElementById('search-input');
    if (searchInput) {
        let debounceTimer;
        searchInput.addEventListener('input', function () {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(function () {
                if (searchInput.value.length === 0 || searchInput.value.length >= 2) {
                    document.getElementById('filter-form').submit();
                }
            }, 600);
        });
    }

    // ── 7. File input label feedback ─────────────────────────
    document.querySelectorAll('input[type="file"]').forEach(function (input) {
        input.addEventListener('change', function () {
            const count = this.files.length;
            if (count > 0) {
                const label = this.closest('.mb-3, .mb-4')?.querySelector('.form-text');
                if (label) {
                    label.innerHTML = `<i class="bi bi-check-circle text-success me-1"></i>Выбрано файлов: <strong>${count}</strong>`;
                }
            }
        });
    });

    // ── 8. Confirm dangerous actions ─────────────────────────
    document.querySelectorAll('[data-confirm]').forEach(function (el) {
        el.addEventListener('click', function (e) {
            if (!confirm(this.dataset.confirm)) {
                e.preventDefault();
            }
        });
    });

    // ── 9. Ticket status badge live update in update form ────
    const statusSelect = document.querySelector('select[name="status"]');
    if (statusSelect) {
        statusSelect.addEventListener('change', function () {
            // Visual feedback — highlight the save button
            const saveBtn = document.getElementById('btn-update-ticket');
            if (saveBtn) {
                saveBtn.classList.add('btn-pulse');
                setTimeout(() => saveBtn.classList.remove('btn-pulse'), 1000);
            }
        });
    }

    // ── 10. Animate stat cards on scroll ─────────────────────
    if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.style.animationDelay = '0s';
                    entry.target.classList.add('visible');
                }
            });
        }, { threshold: 0.1 });

        document.querySelectorAll('.stat-card').forEach(function (card) {
            observer.observe(card);
        });
    }
});
