// OM-1 Immich Bridge - Frontend Logic

const API_BASE = '/api';
let statusPollInterval = null;
let transfersPollInterval = null;

// --- Utility functions ---

async function api(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const config = {
        headers: { 'Content-Type': 'application/json' },
        ...options,
    };
    if (options.body && typeof options.body === 'object') {
        config.body = JSON.stringify(options.body);
    }
    const response = await fetch(url, config);
    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unbekannter Fehler' }));
        throw new Error(error.detail || `HTTP ${response.status}`);
    }
    return response.json();
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

function formatDate(isoString) {
    if (!isoString) return '–';
    return new Date(isoString).toLocaleString('de-DE');
}

function showError(elementId, message) {
    const el = document.getElementById(elementId);
    if (el) {
        el.textContent = message;
        el.style.display = 'block';
    }
}

function hideError(elementId) {
    const el = document.getElementById(elementId);
    if (el) {
        el.style.display = 'none';
    }
}

// --- Tab navigation ---

document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(`tab-${tab}`).classList.add('active');

        // Load data when switching tabs
        if (tab === 'downloads') loadCameraFiles();
        if (tab === 'transfers') loadTransfers();
        if (tab === 'settings') loadSettings();
    });
});

// --- Status polling ---

async function pollStatus() {
    try {
        const status = await api('/status');
        updateConnectionUI(status.camera);
        updateSystemUI(status);
    } catch (e) {
        console.error('Status poll failed:', e);
    }
}

function updateConnectionUI(camera) {
    const statusEl = document.getElementById('connection-status');
    const ipEl = document.getElementById('camera-ip');
    const pairingEl = document.getElementById('pairing-status');
    const sinceEl = document.getElementById('connected-since');
    const errorEl = document.getElementById('connection-error');
    const btnConnect = document.getElementById('btn-connect');
    const btnDisconnect = document.getElementById('btn-disconnect');
    const btnPair = document.getElementById('btn-pair');

    statusEl.textContent = camera.status;
    statusEl.className = 'status-badge ' + camera.status;
    ipEl.textContent = camera.camera_ip || '–';
    pairingEl.textContent = camera.paired ? '✅ Gepairt' : '❌ Nicht gepairt';
    sinceEl.textContent = formatDate(camera.connected_since);

    if (camera.last_error) {
        showError('connection-error', camera.last_error);
    } else {
        hideError('connection-error');
    }

    const isConnected = camera.status === 'connected';
    btnConnect.disabled = isConnected;
    btnDisconnect.disabled = !isConnected;
    btnPair.disabled = !isConnected || camera.paired;
}

function updateSystemUI(status) {
    const demoBadge = document.getElementById('demo-badge');
    const demoStatus = document.getElementById('demo-mode-status');
    if (status.demo_mode) {
        demoBadge.style.display = 'inline-block';
        if (demoStatus) demoStatus.textContent = '✅ Aktiv (simulierte Kamera)';
    } else {
        demoBadge.style.display = 'none';
        if (demoStatus) demoStatus.textContent = '❌ Deaktiviert';
    }
}

// --- Connection actions ---

document.getElementById('btn-discover').addEventListener('click', async () => {
    try {
        await api('/discovery', { method: 'POST' });
        // Poll for results
        setTimeout(loadDiscoveryResults, 2500);
    } catch (e) {
        showError('connection-error', e.message);
    }
});

document.getElementById('btn-connect').addEventListener('click', async () => {
    try {
        await api('/connection', {
            method: 'PUT',
            body: { action: 'connect' }
        });
        setTimeout(pollStatus, 2000);
    } catch (e) {
        showError('connection-error', e.message);
    }
});

document.getElementById('btn-disconnect').addEventListener('click', async () => {
    try {
        await api('/connection', {
            method: 'PUT',
            body: { action: 'disconnect' }
        });
        pollStatus();
    } catch (e) {
        showError('connection-error', e.message);
    }
});

document.getElementById('btn-pair').addEventListener('click', async () => {
    try {
        await api('/connection/pair', { method: 'POST' });
        setTimeout(pollStatus, 1500);
    } catch (e) {
        showError('connection-error', e.message);
    }
});

async function loadDiscoveryResults() {
    try {
        const data = await api('/discovery');
        const container = document.getElementById('discovery-results');
        const list = document.getElementById('discovery-list');

        if (data.results && data.results.length > 0) {
            container.style.display = 'block';
            list.innerHTML = data.results.map(r => `
                <div class="discovery-item">
                    <div>
                        <strong>${r.name}</strong><br>
                        <span class="muted">${r.ip}:${r.port} (${r.mode})</span>
                    </div>
                    <span class="file-badge ${r.paired ? 'downloaded' : ''}">${r.paired ? 'Gepairt' : 'Nicht gepairt'}</span>
                </div>
            `).join('');
        }
    } catch (e) {
        console.error('Failed to load discovery results:', e);
    }
}

// --- Camera files ---

async function loadCameraFiles() {
    const container = document.getElementById('camera-files-list');
    try {
        const status = await api('/status');
        if (status.camera.status !== 'connected') {
            container.innerHTML = '<p class="muted">Kamera verbinden, um Dateien zu sehen.</p>';
            return;
        }

        const data = await api('/camera/files');
        if (data.files.length === 0) {
            container.innerHTML = '<p class="muted">Keine Dateien auf der Kamera gefunden.</p>';
            return;
        }

        container.innerHTML = '<div class="file-list">' + data.files.map(f => `
            <div class="file-item">
                <div class="file-info">
                    <span class="file-name">${f.name}</span>
                    <span class="file-meta">${formatBytes(f.size)} · ${f.format}</span>
                </div>
                <div style="display: flex; gap: 0.5rem; align-items: center;">
                    <span class="file-badge ${f.type}">${f.type === 'photo' ? '📷 Foto' : '🎬 Video'}</span>
                    ${f.downloaded
                        ? '<span class="file-badge downloaded">✓ Geladen</span>'
                        : `<button class="btn btn-small btn-primary" onclick="downloadFile('${f.name}')">⬇️ Laden</button>`
                    }
                </div>
            </div>
        `).join('') + '</div>';
    } catch (e) {
        container.innerHTML = `<p class="error-message">${e.message}</p>`;
    }
}

async function downloadFile(filename) {
    try {
        await api('/camera/download', {
            method: 'POST',
            body: { filename }
        });
        // Switch to transfers tab to see progress
        document.querySelector('[data-tab="transfers"]').click();
    } catch (e) {
        alert('Download fehlgeschlagen: ' + e.message);
    }
}

document.getElementById('btn-refresh-files').addEventListener('click', loadCameraFiles);

document.getElementById('btn-download-all').addEventListener('click', async () => {
    try {
        await api('/camera/download', {
            method: 'POST',
            body: {}
        });
        document.querySelector('[data-tab="transfers"]').click();
    } catch (e) {
        alert('Download fehlgeschlagen: ' + e.message);
    }
});

// --- Transfers ---

async function loadTransfers() {
    const container = document.getElementById('transfers-list');
    try {
        const data = await api('/transfers');
        if (data.transfers.length === 0) {
            container.innerHTML = '<p class="muted">Keine Transfers vorhanden.</p>';
            return;
        }

        // Sort by started_at descending
        const sorted = [...data.transfers].sort((a, b) =>
            new Date(b.started_at) - new Date(a.started_at)
        );

        container.innerHTML = sorted.map(t => `
            <div class="transfer-item">
                <div class="transfer-header">
                    <span class="transfer-name">${t.filename}</span>
                    <span class="transfer-status ${t.status}">${getStatusLabel(t.status)}</span>
                </div>
                ${t.status === 'downloading' ? `
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${t.progress}%"></div>
                    </div>
                ` : ''}
                <div class="transfer-meta">
                    ${formatBytes(t.size)} · ${t.format} ·
                    ${t.target_dir ? `Ziel: <code>${t.target_dir}</code>` : ''}
                    ${t.error ? `<br><span style="color: var(--danger)">Fehler: ${t.error}</span>` : ''}
                    ${t.status === 'failed' ? `<br><button class="btn btn-small btn-secondary" onclick="retryTransfer('${t.id}')">🔄 Wiederholen</button>` : ''}
                </div>
            </div>
        `).join('');
    } catch (e) {
        container.innerHTML = `<p class="error-message">${e.message}</p>`;
    }
}

function getStatusLabel(status) {
    const labels = {
        pending: '⏳ Wartend',
        downloading: '⬇️ Lädt',
        completed: '✅ Fertig',
        failed: '❌ Fehlgeschlagen',
    };
    return labels[status] || status;
}

async function retryTransfer(transferId) {
    try {
        await api(`/transfers/${transferId}/retry`, { method: 'POST' });
        loadTransfers();
    } catch (e) {
        alert('Wiederholung fehlgeschlagen: ' + e.message);
    }
}

document.getElementById('btn-refresh-transfers').addEventListener('click', loadTransfers);

// --- Settings ---

async function loadSettings() {
    try {
        const settings = await api('/settings');
        document.getElementById('setting-host').value = settings.om1_host;
        document.getElementById('setting-port').value = settings.om1_port;
        document.getElementById('setting-mode').value = settings.om1_mode;
        document.getElementById('setting-photo-dir').value = settings.photo_dir;
        document.getElementById('setting-video-dir').value = settings.video_dir;
        document.getElementById('allowed-roots').textContent = settings.allowed_roots.join(', ');
        document.getElementById('staging-dir').textContent = settings.staging_dir;
    } catch (e) {
        console.error('Failed to load settings:', e);
    }
}

document.getElementById('form-folder-settings').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
        await api('/settings', {
            method: 'PUT',
            body: {
                photo_dir: document.getElementById('setting-photo-dir').value,
                video_dir: document.getElementById('setting-video-dir').value,
            }
        });
        alert('✅ Einstellungen gespeichert');
        document.getElementById('error-photo-dir').textContent = '';
        document.getElementById('error-video-dir').textContent = '';
    } catch (e) {
        alert('❌ Fehler: ' + e.message);
    }
});

document.getElementById('form-camera-settings').addEventListener('change', async (e) => {
    e.preventDefault();
    try {
        await api('/settings', {
            method: 'PUT',
            body: {
                om1_host: document.getElementById('setting-host').value,
                om1_port: parseInt(document.getElementById('setting-port').value),
                om1_mode: document.getElementById('setting-mode').value,
            }
        });
    } catch (err) {
        console.error('Failed to save camera settings:', err);
    }
});

async function validateFolder(type) {
    const inputId = type === 'photo' ? 'setting-photo-dir' : 'setting-video-dir';
    const errorId = type === 'photo' ? 'error-photo-dir' : 'error-video-dir';
    const path = document.getElementById(inputId).value;
    const errorEl = document.getElementById(errorId);

    try {
        const result = await api('/folders/validate', {
            method: 'POST',
            body: { path, folder_type: type }
        });
        if (result.valid && result.writable) {
            errorEl.textContent = '✅ ' + result.message;
            errorEl.style.color = 'var(--success)';
        } else {
            errorEl.textContent = '❌ ' + result.message;
            errorEl.style.color = 'var(--danger)';
        }
    } catch (e) {
        errorEl.textContent = '❌ ' + e.message;
        errorEl.style.color = 'var(--danger)';
    }
}

// --- Initialize ---

document.addEventListener('DOMContentLoaded', () => {
    pollStatus();
    loadSettings();

    // Poll status every 3 seconds
    statusPollInterval = setInterval(pollStatus, 3000);

    // Poll transfers every 2 seconds when on transfers tab
    transfersPollInterval = setInterval(() => {
        const transfersTab = document.getElementById('tab-transfers');
        if (transfersTab.classList.contains('active')) {
            loadTransfers();
        }
    }, 2000);
});
