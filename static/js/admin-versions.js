(() => {
    const dialog = document.getElementById('versions-dialog');
    const opener = document.querySelector('[data-versions-open]');
    if (!dialog || !opener) return;

    const body = dialog.querySelector('[data-versions-body]');
    const copyButton = dialog.querySelector('[data-versions-copy]');
    let plainText = '';

    const sections = [
        ['runtime', 'Runtime'],
        ['host', 'Host and Docker'],
        ['services', 'Service containers'],
        ['challenge_images', 'Challenge images'],
        ['browser_libraries', 'Browser libraries'],
        ['frontend_packages', 'Frontend packages (npm)'],
        ['python_packages', 'Python packages (pip)'],
    ];

    function el(tag, text, className) {
        const node = document.createElement(tag);
        if (text != null) node.textContent = text;
        if (className) node.className = className;
        return node;
    }

    function rowsFor(key, items) {
        return items.map(item => {
            if (key === 'services' || key === 'challenge_images') {
                const versions = Object.entries(item.versions || {}).map(([k, v]) => `${k} ${v}`).join(', ');
                return [item.name, item.image, [versions, item.created && `built ${item.created}`].filter(Boolean).join(' · ')];
            }
            const extra = item.scope || item.source || '';
            return [item.name, item.version || 'unknown', extra];
        });
    }

    function render(data) {
        body.replaceChildren();
        const lines = [];
        for (const [key, title] of sections) {
            const items = data[key] || [];
            if (!items.length) continue;
            const rows = rowsFor(key, items);
            const section = el('section');
            section.append(el('h3', `${title} (${items.length})`));
            const table = el('table', null, 'ca-table ca-versions-table');
            const tbody = el('tbody');
            for (const cells of rows) {
                const tr = el('tr');
                cells.forEach((cell, index) => tr.append(el(index === 0 ? 'th' : 'td', cell)));
                tbody.append(tr);
            }
            table.append(tbody);
            section.append(table);
            body.append(section);
            lines.push(`## ${title}`, ...rows.map(cells => cells.filter(Boolean).join('  ')), '');
        }
        plainText = lines.join('\n');
        copyButton.disabled = false;
    }

    async function load() {
        body.textContent = 'Loading…';
        copyButton.disabled = true;
        try {
            const response = await fetch(opener.dataset.url, { headers: { Accept: 'application/json' } });
            if (!response.ok) throw new Error(`Request failed (${response.status})`);
            render(await response.json());
        } catch (error) {
            body.textContent = `Could not load versions: ${error.message}`;
        }
    }

    opener.addEventListener('click', () => {
        dialog.showModal();
        load();
    });
    dialog.querySelector('[data-versions-close]').addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', event => {
        if (event.target === dialog) dialog.close();
    });
    copyButton.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(plainText);
            copyButton.textContent = 'Copied';
        } catch {
            copyButton.textContent = 'Copy failed';
        }
        setTimeout(() => { copyButton.textContent = 'Copy as text'; }, 1500);
    });
})();
