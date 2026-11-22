function getCSRFToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content || '';
}
function fetchWithCSRF(url, options = {}) {
    const headers = new Headers(options.headers || {});
    const method = (options.method || 'GET').toUpperCase();
    if (new URL(url, location.href).origin === location.origin && !['GET', 'HEAD', 'OPTIONS'].includes(method)) {
        headers.set('X-CSRF-Token', getCSRFToken());
    }
    return fetch(url, { ...options, headers });
}
function escapeHtml(value) {
    const element = document.createElement('span');
    element.textContent = String(value ?? '');
    return element.innerHTML;
}
function addFormTokens() {
    document.querySelectorAll('form').forEach(form => {
        if (form.method.toLowerCase() !== 'post' || form.querySelector('[name="csrf_token"]')) return;
        const input = document.createElement('input');
        input.type = 'hidden'; input.name = 'csrf_token'; input.value = getCSRFToken();
        form.appendChild(input);
    });
}
document.addEventListener('DOMContentLoaded', () => {
    addFormTokens();
    document.addEventListener('submit', addFormTokens, true);
    document.querySelectorAll('.navbar a.nav-link').forEach(link => {
        if (link.getAttribute('href') === location.pathname) link.setAttribute('aria-current', 'page');
    });
});

if (document.getElementById('userDropdown')) {
    window.addEventListener('pagehide', event => {
        if (event.persisted) document.documentElement.hidden = true;
    });
    window.addEventListener('pageshow', event => {
        if (event.persisted) window.location.reload();
    });
}

document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-bs-toggle="popover"]').forEach(element => {
        new bootstrap.Popover(element, { container: 'body' });
    });
});

document.addEventListener('DOMContentLoaded', () => {
    const radios = document.querySelectorAll('input[name="ca-mode"]');
    const systemScheme = matchMedia('(prefers-color-scheme: dark)');
    const root = document.documentElement;
    const modeSwitch = document.getElementById('caModeSwitch');
    let preference = 'system';

    function applyPreference(value) {
        preference = value === 'light' || value === 'dark' ? value : 'system';
        const mode = preference === 'system' ? (systemScheme.matches ? 'dark' : 'light') : preference;
        root.dataset.mode = mode;
        root.dataset.bsTheme = mode;
        root.style.colorScheme = mode;
        radios.forEach(radio => { radio.checked = radio.value === preference; });
        if (modeSwitch) {
            const label = `Switch to ${mode === 'dark' ? 'light' : 'dark'} mode`;
            modeSwitch.title = label;
            modeSwitch.setAttribute('aria-label', label);
        }
    }

    function savePreference() {
        try {
            localStorage.setItem('ca-mode', preference);
        } catch {
            // Keep the current choice when storage is unavailable.
        }
    }

    try {
        applyPreference(localStorage.getItem('ca-mode') ?? 'dark');
    } catch {
        applyPreference('dark');
    }

    radios.forEach(radio => radio.addEventListener('change', () => {
        applyPreference(radio.value);
        savePreference();
    }));

    if (modeSwitch) modeSwitch.addEventListener('click', () => {
        applyPreference(root.dataset.mode === 'dark' ? 'light' : 'dark');
        savePreference();
    });

    systemScheme.addEventListener('change', () => applyPreference(preference));
    window.addEventListener('storage', event => {
        if (event.key === 'ca-mode' || event.key === null) applyPreference(event.newValue ?? 'dark');
    });
});
