/**
 * Main JavaScript for Job Automation System
 */

// Global configuration
const API_BASE_URL = '/api';

// DOM Ready
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});

function initializeApp() {
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Initialize popovers
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });

    // Load notifications if user is logged in
    if (document.querySelector('.notification-badge')) {
        loadNotifications();
    }

    // Initialize form validation
    initializeFormValidation();

    // Initialize AJAX handlers
    initializeAjaxHandlers();
}

// API Helper Functions
async function apiGet(endpoint) {
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            credentials: 'same-origin'
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API GET Error:', error);
        throw error;
    }
}

async function apiPost(endpoint, data) {
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            credentials: 'same-origin',
            body: JSON.stringify(data)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || `HTTP error! status: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API POST Error:', error);
        throw error;
    }
}

async function apiPut(endpoint, data) {
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            credentials: 'same-origin',
            body: JSON.stringify(data)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || `HTTP error! status: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API PUT Error:', error);
        throw error;
    }
}

async function apiDelete(endpoint) {
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            method: 'DELETE',
            headers: {
                'Accept': 'application/json'
            },
            credentials: 'same-origin'
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || `HTTP error! status: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API DELETE Error:', error);
        throw error;
    }
}

// Notification Functions
async function loadNotifications() {
    try {
        const data = await apiGet('/notifications?unread_only=true&per_page=5');
        updateNotificationBadge(data.unread_count);
        renderNotifications(data.notifications);
    } catch (error) {
        console.error('Failed to load notifications:', error);
    }
}

function updateNotificationBadge(count) {
    const badge = document.querySelector('.notification-badge');
    if (badge) {
        if (count > 0) {
            badge.textContent = count > 99 ? '99+' : count;
            badge.style.display = 'inline';
        } else {
            badge.style.display = 'none';
        }
    }
}

function renderNotifications(notifications) {
    const list = document.querySelector('.notification-list');
    if (!list) return;

    if (notifications.length === 0) {
        list.innerHTML = '<div class="dropdown-item text-muted">No new notifications</div>';
        return;
    }

    list.innerHTML = notifications.map(notification => `
        <a class="dropdown-item notification-item ${notification.is_read ? '' : 'unread'}" 
           href="${notification.link_url || '#'}" 
           data-id="${notification.id}">
            <div class="d-flex align-items-start">
                <div class="notification-icon bg-${notification.notification_type || 'info'}-soft">
                    <i class="fas fa-${getNotificationIcon(notification.notification_type)}"></i>
                </div>
                <div class="notification-content ms-2">
                    <div class="notification-title">${notification.title}</div>
                    <div class="notification-message small text-muted">${notification.message}</div>
                    <div class="notification-time small text-muted mt-1">
                        ${formatTimeAgo(notification.created_at)}
                    </div>
                </div>
            </div>
        </a>
    `).join('');
}

function getNotificationIcon(type) {
    const icons = {
        'success': 'check-circle',
        'warning': 'exclamation-triangle',
        'error': 'times-circle',
        'info': 'info-circle'
    };
    return icons[type] || 'bell';
}

function formatTimeAgo(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const diff = now - date;
    
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);
    
    if (minutes < 1) return 'Just now';
    if (minutes < 60) return `${minutes}m ago`;
    if (hours < 24) return `${hours}h ago`;
    if (days < 7) return `${days}d ago`;
    return date.toLocaleDateString();
}

// Form Validation
function initializeFormValidation() {
    const forms = document.querySelectorAll('.needs-validation');
    
    forms.forEach(form => {
        form.addEventListener('submit', function(event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        });
    });

    // Password confirmation validation
    const passwordInputs = document.querySelectorAll('input[type="password"]');
    passwordInputs.forEach(input => {
        if (input.id === 'confirm_password') {
            input.addEventListener('input', function() {
                const password = document.getElementById('password');
                if (password && this.value !== password.value) {
                    this.setCustomValidity('Passwords do not match');
                } else {
                    this.setCustomValidity('');
                }
            });
        }
    });
}

// AJAX Handlers
function initializeAjaxHandlers() {
    // Handle AJAX links
    document.addEventListener('click', function(e) {
        const link = e.target.closest('[data-ajax]');
        if (link) {
            e.preventDefault();
            handleAjaxAction(link);
        }
    });

    // Handle delete confirmations
    document.addEventListener('click', function(e) {
        const btn = e.target.closest('[data-delete]');
        if (btn) {
            e.preventDefault();
            confirmDelete(btn);
        }
    });
}

async function handleAjaxAction(element) {
    const action = element.dataset.ajax;
    const url = element.getAttribute('href') || element.dataset.url;
    const method = element.dataset.method || 'POST';
    
    try {
        showLoading(element);
        
        let result;
        switch (method.toUpperCase()) {
            case 'GET':
                result = await apiGet(url.replace('/api', ''));
                break;
            case 'POST':
                result = await apiPost(url.replace('/api', ''), {});
                break;
            case 'PUT':
                result = await apiPut(url.replace('/api', ''), {});
                break;
            case 'DELETE':
                result = await apiDelete(url.replace('/api', ''));
                break;
        }
        
        showSuccess(element, result.message || 'Success!');
        
        // Reload page or refresh data
        if (element.dataset.reload) {
            setTimeout(() => location.reload(), 1000);
        }
    } catch (error) {
        showError(element, error.message || 'An error occurred');
    } finally {
        hideLoading(element);
    }
}

function confirmDelete(element) {
    const item = element.dataset.delete;
    const url = element.getAttribute('href') || element.dataset.url;
    
    if (confirm(`Are you sure you want to delete this ${item}? This action cannot be undone.`)) {
        apiDelete(url.replace('/api', ''))
            .then(() => {
                showToast('success', 'Deleted successfully');
                if (element.dataset.reload !== 'false') {
                    location.reload();
                }
            })
            .catch(error => {
                showToast('error', error.message || 'Failed to delete');
            });
    }
}

// UI Helpers
function showLoading(element) {
    element.disabled = true;
    element.dataset.originalText = element.innerHTML;
    element.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Loading...';
}

function hideLoading(element) {
    element.disabled = false;
    if (element.dataset.originalText) {
        element.innerHTML = element.dataset.originalText;
    }
}

function showSuccess(element, message) {
    showToast('success', message);
}

function showError(element, message) {
    showToast('error', message);
}

function showToast(type, message) {
    // Create toast element
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type === 'success' ? 'success' : 'danger'} border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                <i class="fas fa-${type === 'success' ? 'check-circle' : 'exclamation-circle'} me-2"></i>
                ${message}
            </div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    
    // Add to container or create one
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container position-fixed top-0 end-0 p-3';
        document.body.appendChild(container);
    }
    
    container.appendChild(toast);
    
    // Show toast
    const bsToast = new bootstrap.Toast(toast, { delay: 5000 });
    bsToast.show();
    
    // Remove after hidden
    toast.addEventListener('hidden.bs.toast', () => {
        toast.remove();
    });
}

// Job Posting Functions
async function postJob(jobId, platforms) {
    try {
        const result = await apiPost(`/jobs/${jobId}/post`, { platforms });
        showToast('success', result.message);
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

async function closeJob(jobId) {
    try {
        const result = await apiPost(`/jobs/${jobId}/close`, {});
        showToast('success', 'Job closed successfully');
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

async function duplicateJob(jobId) {
    try {
        const result = await apiPost(`/jobs/${jobId}/duplicate`, {});
        showToast('success', 'Job duplicated successfully');
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

// Applicant Functions
async function updateApplicantStatus(applicantId, status) {
    try {
        const result = await apiPut(`/applicants/${applicantId}`, { status });
        showToast('success', 'Status updated');
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

async function messageApplicant(applicantId, message) {
    try {
        const result = await apiPost(`/applicants/${applicantId}/message`, { message });
        showToast('success', 'Message sent successfully');
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

// Template Functions
async function applyTemplate(templateId, data) {
    try {
        const result = await apiPost(`/templates/${templateId}/apply`, data);
        showToast('success', 'Template applied successfully');
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

// Scheduled Job Functions
async function toggleScheduledJob(jobId, status) {
    try {
        const result = await apiPut(`/scheduled-jobs/${jobId}`, { status });
        showToast('success', `Job ${status === 'active' ? 'activated' : 'paused'}`);
        return result;
    } catch (error) {
        showToast('error', error.message);
        throw error;
    }
}

// Analytics Functions
async function loadDashboardAnalytics() {
    try {
        const data = await apiGet('/analytics/dashboard');
        return data;
    } catch (error) {
        console.error('Failed to load analytics:', error);
        return null;
    }
}

// Search and Filter Functions
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Initialize search functionality
document.addEventListener('DOMContentLoaded', function() {
    const searchInputs = document.querySelectorAll('[data-search]');
    searchInputs.forEach(input => {
        const debouncedSearch = debounce(function(e) {
            const target = e.target.dataset.search;
            performSearch(target, e.target.value);
        }, 300);
        
        input.addEventListener('input', debouncedSearch);
    });
});

async function performSearch(target, query) {
    if (!query || query.length < 2) return;
    
    try {
        let endpoint;
        switch (target) {
            case 'jobs':
                endpoint = `/jobs?search=${encodeURIComponent(query)}`;
                break;
            case 'applicants':
                endpoint = `/applicants?search=${encodeURIComponent(query)}`;
                break;
            default:
                return;
        }
        
        const results = await apiGet(endpoint);
        // Update UI with results
        updateSearchResults(target, results);
    } catch (error) {
        console.error('Search error:', error);
    }
}

function updateSearchResults(target, data) {
    // This would be implemented per-page
    const event = new CustomEvent('searchResults', { detail: { target, data } });
    document.dispatchEvent(event);
}

// Export functions for global access
window.JobAuto = {
    apiGet,
    apiPost,
    apiPut,
    apiDelete,
    postJob,
    closeJob,
    duplicateJob,
    updateApplicantStatus,
    messageApplicant,
    applyTemplate,
    toggleScheduledJob,
    loadDashboardAnalytics,
    showToast,
    confirmDelete,
    debounce
};
