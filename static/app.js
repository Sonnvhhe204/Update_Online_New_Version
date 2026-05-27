// =========================================================
// CONFIGURATION
// =========================================================

const API_BASE = window.location.origin;
let adminToken = localStorage.getItem('adminToken') || null;

// =========================================================
// TOAST NOTIFICATIONS
// =========================================================

function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast-notification ${type}`;
    
    const icons = {
        success: 'check-circle',
        danger: 'exclamation-circle',
        warning: 'exclamation-triangle',
        info: 'info-circle'
    };

    toast.innerHTML = `
        <i class="bi bi-${icons[type] || 'info-circle'}"></i>
        <span>${message}</span>
    `;

    container.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 3000);
}

// =========================================================
// HELPER FUNCTIONS
// =========================================================

function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
}

function formatDate(dateString) {
    if (!dateString) return '-';
    try {
        const date = new Date(dateString);
        return date.toLocaleString('vi-VN');
    } catch {
        return dateString;
    }
}

let confirmAction = null;

function showConfirm(message, onConfirm) {
    const modalEl = document.getElementById('confirmModal');
    const confirmBody = document.getElementById('confirmBody');
    const confirmBtn = document.getElementById('confirmBtn');

    confirmBody.textContent = message;
    confirmAction = onConfirm;

    const modal = new bootstrap.Modal(modalEl);
    modal.show();

    confirmBtn.onclick = () => {
        modal.hide();
        if (typeof confirmAction === 'function') {
            confirmAction();
        }
    };
}

async function deleteRelease(version) {
    try {
        const response = await fetch(`${API_BASE}/admin/releases/${encodeURIComponent(version)}`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${adminToken}`,
            },
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'Failed to delete release');
        }

        showToast(`Release ${version} deleted`, 'success');
        loadReleases();
    } catch (error) {
        console.error('Delete release error:', error);
        showToast(error.message || 'Failed to delete release', 'danger');
    }
}

function confirmReleaseDelete(version) {
    showConfirm(
        `Are you sure you want to delete release ${version}? This will remove the ZIP file and the release record.`,
        () => deleteRelease(version),
    );
}

function updateClock() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
    });
    const clockEl = document.getElementById('currentTime');
    if (clockEl) {
        clockEl.textContent = timeString;
    }
}

// =========================================================
// PAGE NAVIGATION
// =========================================================

function showPage(pageName) {
    // Hide all pages
    document.querySelectorAll('.page').forEach(page => {
        page.classList.remove('active');
    });

    // Show selected page
    const page = document.getElementById(pageName + 'Page');
    if (page) {
        page.classList.add('active');
    }

    // Update nav active state
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.remove('active');
    });
    
    const activeNav = document.querySelector(`[data-page="${pageName}"]`);
    if (activeNav) {
        activeNav.classList.add('active');
    }

    // Update page title
    const titles = {
        dashboard: 'Dashboard',
        devices: 'Device Monitoring',
        upload: 'Upload Release',
        releases: 'Release History',
    };
    document.getElementById('pageTitle').textContent = titles[pageName] || 'Dashboard';

    // Load page specific data
    if (pageName === 'devices') {
        loadDevices();
    } else if (pageName === 'releases') {
        loadReleases();
    } else if (pageName === 'dashboard') {
        loadDashboard();
    }

    // Close sidebar on mobile
    const sidebar = document.querySelector('.sidebar');
    if (window.innerWidth < 992) {
        sidebar.classList.remove('active');
    }
}

// =========================================================
// LOGIN / LOGOUT
// =========================================================

document.getElementById('loginForm').addEventListener('submit', async (e) => {
    e.preventDefault();

    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    const errorDiv = document.getElementById('loginError');

    try {
        const response = await fetch(`${API_BASE}/admin/login`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ username, password }),
        });

        if (!response.ok) {
            errorDiv.classList.remove('d-none');
            showToast('Invalid credentials', 'danger');
            return;
        }

        const data = await response.json();
        adminToken = data.access_token;
        localStorage.setItem('adminToken', adminToken);

        // Hide login, show dashboard
        document.getElementById('loginPage').classList.add('d-none');
        document.getElementById('mainDashboard').classList.remove('d-none');
        document.getElementById('adminName').textContent = username;

        showToast('Login successful!', 'success');
        loadDashboard();
    } catch (error) {
        console.error('Login error:', error);
        errorDiv.classList.remove('d-none');
        showToast('Login failed', 'danger');
    }
});

document.getElementById('logoutBtn').addEventListener('click', () => {
    localStorage.removeItem('adminToken');
    adminToken = null;
    document.getElementById('loginPage').classList.remove('d-none');
    document.getElementById('mainDashboard').classList.add('d-none');
    document.getElementById('loginForm').reset();
    showToast('Logged out successfully', 'info');
});

// =========================================================
// DASHBOARD
// =========================================================

async function loadDashboard() {
    try {
        const [devicesRes, releasesRes] = await Promise.all([
            fetch(`${API_BASE}/admin/devices`, {
                headers: { 'Authorization': `Bearer ${adminToken}` },
            }),
            fetch(`${API_BASE}/admin/releases`, {
                headers: { 'Authorization': `Bearer ${adminToken}` },
            }),
        ]);

        const devicesData = await devicesRes.json();
        const releasesData = await releasesRes.json();

        const devices = devicesData.devices || [];
        const releases = releasesData.releases || [];

        // Update stat cards
        const onlineCount = devices.filter(d => d.online).length;
        const offlineCount = devices.length - onlineCount;
        const forceUpdateCount = releases.filter(r => r.force_update).length;

        document.getElementById('totalDevices').textContent = devices.length;
        document.getElementById('onlineDevices').textContent = onlineCount;
        document.getElementById('offlineDevices').textContent = offlineCount;
        document.getElementById('totalReleases').textContent = releases.length;
        document.getElementById('forceUpdates').textContent = forceUpdateCount;

        if (releases.length > 0) {
            document.getElementById('latestRelease').textContent = releases[0].version;
        }
    } catch (error) {
        console.error('Dashboard load error:', error);
        showToast('Failed to load dashboard', 'danger');
    }
}

// =========================================================
// DEVICES PAGE
// =========================================================

async function loadDevices() {
    try {
        document.getElementById('devicesLoading').classList.remove('d-none');
        document.getElementById('devicesTableContainer').classList.add('d-none');
        document.getElementById('emptyDevices').classList.add('d-none');

        const response = await fetch(`${API_BASE}/admin/devices`, {
            headers: { 'Authorization': `Bearer ${adminToken}` },
        });

        const data = await response.json();
        const devices = data.devices || [];

        document.getElementById('devicesLoading').classList.add('d-none');

        if (devices.length === 0) {
            document.getElementById('emptyDevices').classList.remove('d-none');
            return;
        }

        renderDevicesTable(devices);
        document.getElementById('devicesTableContainer').classList.remove('d-none');
    } catch (error) {
        console.error('Devices load error:', error);
        document.getElementById('devicesLoading').classList.add('d-none');
        showToast('Failed to load devices', 'danger');
    }
}

function renderDevicesTable(devices) {
    const tbody = document.getElementById('devicesTableBody');
    tbody.innerHTML = '';

    devices.forEach(device => {
        const row = document.createElement('tr');
        const statusBadge = device.online 
            ? '<span class="badge-online"><i class="bi bi-circle-fill"></i> Online</span>'
            : '<span class="badge-offline"><i class="bi bi-circle-fill"></i> Offline</span>';

        row.innerHTML = `
            <td><strong>${device.device_id}</strong></td>
            <td>${device.hostname || '-'}</td>
            <td>${device.ip || '-'}</td>
            <td><span class="badge bg-primary">${device.current_version}</span></td>
            <td>${formatDate(device.last_seen)}</td>
            <td>${statusBadge}</td>
            <td>${device.port || '-'}</td>
            <td>
                <button class="btn btn-sm btn-danger delete-device-btn" data-device-id="${device.device_id}" title="Delete device">
                    <i class="bi bi-trash"></i>
                </button>
            </td>
        `;
        tbody.appendChild(row);
    });

    // Search functionality
    document.getElementById('deviceSearchBox').addEventListener('input', function(e) {
        const searchTerm = e.target.value.toLowerCase();
        document.querySelectorAll('#devicesTableBody tr').forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(searchTerm) ? '' : 'none';
        });
    }, { once: false });
}

document.getElementById('refreshDevicesBtn').addEventListener('click', loadDevices);

const addDeviceModal = new bootstrap.Modal(document.getElementById('addDeviceModal'));

document.getElementById('openAddDeviceBtn').addEventListener('click', () => {
    addDeviceModal.show();
});

    // Delete device handler (called from delete buttons)
    async function deleteDevice(deviceId) {
        if (!deviceId) return;

        if (!confirm(`Delete device "${deviceId}"? This action cannot be undone.`)) return;

        try {
            const response = await fetch(`${API_BASE}/admin/devices/${encodeURIComponent(deviceId)}`, {
                method: 'DELETE',
                headers: {
                    'Authorization': `Bearer ${adminToken}`
                },
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Failed to delete device');
            }

            const data = await response.json();
            showToast(`Device ${data.device_id} deleted`, 'success');
            loadDevices();
        } catch (error) {
            console.error('Delete device error:', error);
            showToast(error.message || 'Failed to delete device', 'danger');
        }
    }

    // Delegate click events for dynamically created delete buttons
    document.addEventListener('click', (e) => {
        const btn = e.target.closest && e.target.closest('.delete-device-btn');
        if (btn) {
            const id = btn.getAttribute('data-device-id');
            deleteDevice(id);
        }
    });

document.getElementById('submitAddDeviceBtn').addEventListener('click', async () => {
    const deviceId = document.getElementById('newDeviceId').value.trim();

    if (!deviceId) {
        showToast('Please enter a device ID.', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/admin/devices`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${adminToken}`
            },
            body: JSON.stringify({
                device_id: deviceId
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to add device');
        }

        const data = await response.json();
        showToast(`Device ${data.device_id} added successfully`, 'success');
        addDeviceModal.hide();
        loadDevices();
    } catch (error) {
        console.error('Add device error:', error);
        showToast(error.message || 'Failed to add device', 'danger');
    }
});

// =========================================================
// UPLOAD PAGE
// =========================================================

const dragDropZone = document.getElementById('dragDropZone');
const fileInput = document.getElementById('fileInput');

dragDropZone.addEventListener('click', () => fileInput.click());

dragDropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dragDropZone.classList.add('dragover');
});

dragDropZone.addEventListener('dragleave', () => {
    dragDropZone.classList.remove('dragover');
});

dragDropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dragDropZone.classList.remove('dragover');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        fileInput.files = files;
        updateFileInfo(files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        updateFileInfo(e.target.files[0]);
    }
});

function updateFileInfo(file) {
    if (!file.name.endsWith('.zip')) {
        showToast('Only ZIP files are allowed', 'warning');
        fileInput.value = '';
        return;
    }
    document.getElementById('fileInfo').textContent = `📦 ${file.name} (${formatBytes(file.size)})`;
}

document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();

    if (!fileInput.files.length) {
        showToast('Please select a file', 'warning');
        return;
    }

    const version = document.getElementById('releaseVersion').value;
    const releaseNotes = document.getElementById('releaseNotes').value;
    const forceUpdate = document.getElementById('forceUpdateCheckbox').checked;
    const file = fileInput.files[0];

    const formData = new FormData();
    formData.append('version', version);
    formData.append('release_notes', releaseNotes);
    formData.append('force_update', forceUpdate);
    formData.append('file', file);

    try {
        document.getElementById('uploadProgress').classList.remove('d-none');
        document.getElementById('progressBar').style.width = '0%';
        document.getElementById('progressText').textContent = '0%';

        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener('progress', (e) => {
            if (e.lengthComputable) {
                const percentComplete = (e.loaded / e.total) * 100;
                document.getElementById('progressBar').style.width = percentComplete + '%';
                document.getElementById('progressText').textContent = Math.round(percentComplete) + '%';
            }
        });

        xhr.addEventListener('load', () => {
            if (xhr.status === 200) {
                showToast('Upload successful!', 'success');
                document.getElementById('uploadForm').reset();
                document.getElementById('uploadProgress').classList.add('d-none');
                document.getElementById('fileInfo').textContent = '';
                loadReleases();
                loadDashboard();
            } else {
                const error = JSON.parse(xhr.responseText);
                showToast(error.detail || 'Upload failed', 'danger');
                document.getElementById('uploadProgress').classList.add('d-none');
            }
        });

        xhr.addEventListener('error', () => {
            showToast('Upload failed', 'danger');
            document.getElementById('uploadProgress').classList.add('d-none');
        });

        xhr.open('POST', `${API_BASE}/admin/upload`);
        xhr.setRequestHeader('Authorization', `Bearer ${adminToken}`);
        xhr.send(formData);
    } catch (error) {
        console.error('Upload error:', error);
        showToast('Upload failed', 'danger');
        document.getElementById('uploadProgress').classList.add('d-none');
    }
});

// =========================================================
// RELEASES PAGE
// =========================================================

async function loadReleases() {
    try {
        document.getElementById('releasesLoading').classList.remove('d-none');
        document.getElementById('releasesTableContainer').classList.add('d-none');
        document.getElementById('emptyReleases').classList.add('d-none');

        const response = await fetch(`${API_BASE}/admin/releases`, {
            headers: { 'Authorization': `Bearer ${adminToken}` },
        });

        const data = await response.json();
        const releases = data.releases || [];

        document.getElementById('releasesLoading').classList.add('d-none');

        if (releases.length === 0) {
            document.getElementById('emptyReleases').classList.remove('d-none');
            return;
        }

        renderReleasesTable(releases);
        document.getElementById('releasesTableContainer').classList.remove('d-none');
    } catch (error) {
        console.error('Releases load error:', error);
        document.getElementById('releasesLoading').classList.add('d-none');
        showToast('Failed to load releases', 'danger');
    }
}

function renderReleasesTable(releases) {
    const tbody = document.getElementById('releasesTableBody');
    tbody.innerHTML = '';

    releases.forEach(release => {
        const row = document.createElement('tr');
        const forceLabel = release.force_update 
            ? '<span class="badge bg-danger">Yes</span>' 
            : '<span class="badge bg-secondary">No</span>';

        row.innerHTML = `
            <td><strong>${release.version}</strong></td>
            <td>${release.filename}</td>
            <td><code style="font-size: 0.8rem;">${release.sha256.substring(0, 16)}...</code></td>
            <td>${formatBytes(release.size_bytes)}</td>
            <td>${formatDate(release.uploaded_at)}</td>
            <td>${forceLabel}</td>
            <td>
                <div class="d-flex gap-1 flex-wrap">
                    <a href="${API_BASE}/releases/${release.filename}" class="btn btn-sm btn-primary" download>
                        <i class="bi bi-download"></i> Download
                    </a>
                    <button type="button" class="btn btn-sm btn-danger btn-delete-release">
                        <i class="bi bi-trash"></i> Delete
                    </button>
                </div>
            </td>
        `;

        row.querySelector('.btn-delete-release').addEventListener('click', () => {
            confirmReleaseDelete(release.version);
        });

        tbody.appendChild(row);
    });

    // Search functionality
    document.getElementById('releaseSearchBox').addEventListener('input', function(e) {
        const searchTerm = e.target.value.toLowerCase();
        document.querySelectorAll('#releasesTableBody tr').forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(searchTerm) ? '' : 'none';
        });
    }, { once: false });
}

// =========================================================
// NAVIGATION
// =========================================================

document.querySelectorAll('[data-page]').forEach(link => {
    link.addEventListener('click', (e) => {
        e.preventDefault();
        const page = link.dataset.page;
        showPage(page);
    });
});

// Sidebar toggle (mobile)
document.getElementById('toggleSidebar').addEventListener('click', () => {
    const sidebar = document.querySelector('.sidebar');
    sidebar.classList.toggle('active');
});

// =========================================================
// INITIALIZATION
// =========================================================

function init() {
    // Update clock
    updateClock();
    setInterval(updateClock, 1000);

    // Check if already logged in
    if (adminToken) {
        document.getElementById('loginPage').classList.add('d-none');
        document.getElementById('mainDashboard').classList.remove('d-none');
        loadDashboard();
    } else {
        document.getElementById('loginPage').classList.remove('d-none');
        document.getElementById('mainDashboard').classList.add('d-none');
    }
}

// Start when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}