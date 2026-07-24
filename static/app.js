// Task Control Center Frontend Application JavaScript

let currentFilter = 'all';
let searchQuery = '';

document.addEventListener('DOMContentLoaded', () => {
    fetchTasks();
    fetchStats();

    // Attach Create Task form submit listener
    const createForm = document.getElementById('create-task-form');
    if (createForm) {
        createForm.addEventListener('submit', handleCreateTask);
    }

    // Attach Edit Task form submit listener
    const editForm = document.getElementById('edit-task-form');
    if (editForm) {
        editForm.addEventListener('submit', handleSaveEdit);
    }
});

// Fetch all tasks from FastAPI backend
async function fetchTasks() {
    showSpinner(true);
    try {
        let url = '/tasks?';
        if (currentFilter === 'open') url += 'done=false&';
        if (currentFilter === 'done') url += 'done=true&';
        if (searchQuery.trim()) url += `search=${encodeURIComponent(searchQuery.trim())}&`;

        const response = await fetch(url);
        if (!response.ok) throw new Error('Failed to load tasks');

        const tasks = await response.json();
        renderTaskList(tasks);
        fetchStats();
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        showSpinner(false);
    }
}

// Fetch stats overview from /stats endpoint
async function fetchStats() {
    try {
        const response = await fetch('/stats');
        if (!response.ok) return;
        const stats = await response.json();

        document.getElementById('stat-total').innerText = stats.total ?? 0;
        document.getElementById('stat-open').innerText = stats.open ?? 0;
        document.getElementById('stat-done').innerText = stats.done ?? 0;
    } catch (e) {
        console.error("Error fetching stats:", e);
    }
}

// Render tasks list dynamically
function renderTaskList(tasks) {
    const listElement = document.getElementById('task-list');
    const emptyState = document.getElementById('empty-state');
    listElement.innerHTML = '';

    if (!tasks || tasks.length === 0) {
        emptyState.classList.remove('hidden');
        return;
    }

    emptyState.classList.add('hidden');

    tasks.forEach(task => {
        const li = document.createElement('li');
        li.className = `task-item ${task.done ? 'completed' : ''}`;
        li.dataset.id = task.id;

        li.innerHTML = `
            <div class="task-left">
                <label class="custom-checkbox">
                    <input type="checkbox" ${task.done ? 'checked' : ''} onchange="toggleTaskDone(${task.id}, this.checked)">
                    <span class="checkmark"></span>
                </label>
                <span class="task-title">${escapeHtml(task.title)}</span>
            </div>
            <div class="task-right">
                <span class="task-badge ${task.done ? 'badge-done' : 'badge-open'}">
                    ${task.done ? 'Completed' : 'Pending'}
                </span>
                <div class="task-actions">
                    <button class="action-btn" onclick="openEditModal(${task.id}, '${escapeQuotes(task.title)}', ${task.done})" title="Edit Task">
                        <i class="fa-regular fa-pen-to-square"></i>
                    </button>
                    <button class="action-btn delete-btn" onclick="deleteTask(${task.id})" title="Delete Task">
                        <i class="fa-regular fa-trash-can"></i>
                    </button>
                </div>
            </div>
        `;
        listElement.appendChild(li);
    });
}

// Create new task
async function handleCreateTask(e) {
    e.preventDefault();
    const input = document.getElementById('task-title-input');
    const title = input.value.trim();
    if (!title) return;

    try {
        const response = await fetch('/tasks', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title })
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Failed to create task');

        input.value = '';
        showToast(`Task #${data.id} created successfully!`, 'success');
        fetchTasks();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Toggle Task Completion state
async function toggleTaskDone(id, done) {
    try {
        const response = await fetch(`/tasks/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ done })
        });

        if (!response.ok) throw new Error('Failed to update status');
        showToast(`Task #${id} marked as ${done ? 'Completed' : 'Pending'}`, 'success');
        fetchTasks();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Delete Task
async function deleteTask(id) {
    if (!confirm(`Are you sure you want to delete Task #${id}?`)) return;

    try {
        const response = await fetch(`/tasks/${id}`, { method: 'DELETE' });
        if (!response.ok) throw new Error('Failed to delete task');

        showToast(`Task #${id} deleted`, 'success');
        fetchTasks();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Edit Modal Functions
function openEditModal(id, title, done) {
    document.getElementById('edit-task-id').value = id;
    document.getElementById('edit-task-title').value = title;
    document.getElementById('edit-task-done').checked = done;
    document.getElementById('edit-modal').classList.remove('hidden');
}

function closeEditModal() {
    document.getElementById('edit-modal').classList.add('hidden');
}

async function handleSaveEdit(e) {
    e.preventDefault();
    const id = document.getElementById('edit-task-id').value;
    const title = document.getElementById('edit-task-title').value.trim();
    const done = document.getElementById('edit-task-done').checked;

    try {
        const response = await fetch(`/tasks/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title, done })
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Failed to update task');

        closeEditModal();
        showToast(`Task #${id} updated successfully`, 'success');
        fetchTasks();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Reset Tasks to Default
async function resetTasks() {
    if (!confirm("Are you sure you want to reset all tasks to default state?")) return;

    try {
        const response = await fetch('/reset', { method: 'POST' });
        const data = await response.json();
        if (!response.ok) throw new Error('Failed to reset tasks');

        showToast(data.message || 'Tasks reset to defaults', 'success');
        fetchTasks();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Ping Redis Cache
async function pingRedis() {
    try {
        const response = await fetch('/redis-ping');
        const data = await response.json();

        if (response.ok && data.status === 'ok') {
            document.getElementById('stat-redis').innerText = 'Connected';
            document.getElementById('stat-redis').className = 'stat-value status-text-green';
            showToast(`Redis Cache Ping: PONG (${data.redis_ping})`, 'success');
        } else {
            document.getElementById('stat-redis').innerText = 'Offline';
            document.getElementById('stat-redis').className = 'stat-value';
            showToast(data.message || 'Redis connection unavailable', 'error');
        }
    } catch (err) {
        showToast('Redis server offline', 'error');
    }
}

// Filter and Search handlers
function setFilter(filter) {
    currentFilter = filter;
    document.querySelectorAll('.filter-tab').forEach(tab => {
        tab.classList.toggle('active', tab.dataset.filter === filter);
    });
    fetchTasks();
}

let searchDebounceTimer;
function handleSearch() {
    clearTimeout(searchDebounceTimer);
    searchDebounceTimer = setTimeout(() => {
        searchQuery = document.getElementById('search-input').value;
        fetchTasks();
    }, 250);
}

// UI Utilities
function showSpinner(show) {
    const spinner = document.getElementById('loading-spinner');
    if (spinner) {
        spinner.classList.toggle('hidden', !show);
    }
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    const icon = type === 'success' ? 'fa-circle-check' : 'fa-circle-exclamation';
    toast.innerHTML = `<i class="fa-solid ${icon}"></i> <span>${escapeHtml(message)}</span>`;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/[&<>"']/g, match => {
        const escapeMap = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
        return escapeMap[match];
    });
}

function escapeQuotes(str) {
    if (!str) return '';
    return str.replace(/'/g, "\\'").replace(/"/g, '&quot;');
}
