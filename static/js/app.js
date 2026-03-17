// AI-Powered Outage Prediction System Frontend
const API_BASE = window.location.origin;

// Request cancellation management by tab
const tabAbortControllers = {
    dashboard: null,
    resources: null,
    monitors: null,
    predictions: null,
    critical: null,
    reports: null
};

function cancelTabRequests(tabName) {
    if (tabAbortControllers[tabName]) {
        tabAbortControllers[tabName].abort();
    }
    // Create a new AbortController for this tab
    tabAbortControllers[tabName] = new AbortController();
}

function getTabAbortSignal(tabName) {
    if (!tabAbortControllers[tabName]) {
        tabAbortControllers[tabName] = new AbortController();
    }
    return tabAbortControllers[tabName].signal;
}

// Tab Management
function showTab(evt, tabName) {
    // Cancel all pending requests from the previous tab
    Object.keys(tabAbortControllers).forEach(tab => {
        if (tab !== tabName && tabAbortControllers[tab]) {
            try {
                tabAbortControllers[tab].abort();
            } catch (e) {
                // Ignore errors if controller is already aborted
            }
        }
    });

    // Create fresh AbortController for the new tab
    cancelTabRequests(tabName);

    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });

    // Remove active class from all buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });

    // Show selected tab
    document.getElementById(tabName + '-tab').classList.add('active');
    if (evt && evt.target) {
        evt.target.classList.add('active');
    }

    // Load data for the selected tab
    switch(tabName) {
        case 'dashboard':
            loadDashboardData();
            break;
        case 'resources':
            loadResourcesByCategory();
            break;
        case 'monitors':
            // Refresh category filter options and load monitors
            loadCategoryFilterOptions();
            loadMonitors();
            break;
        case 'predictions':
            loadPredictions();
            break;
        case 'critical':
            loadCriticalResources();
            break;
        case 'reports':
            loadReports();
            break;
    }
}

// Helper function to format contributing factors
function formatContributingFactors(factors) {
    if (!factors || factors === 'No data') return 'No data available';
    
    try {
        // Try to parse as JSON
        const parsed = JSON.parse(factors);
        if (Array.isArray(parsed)) {
            return parsed.join(', ');
        } else if (typeof parsed === 'object') {
            return Object.entries(parsed).map(([key, value]) => `${key}: ${value}`).join(', ');
        }
        return factors;
    } catch (e) {
        // Not JSON, return as is
        return factors;
    }
}

// Helper function to format AI analysis
function formatAIAnalysis(analysis) {
    if (!analysis) return '<p>No AI analysis available.</p>';
    
    try {
        const parsed = JSON.parse(analysis);
        let html = '';
        
        if (parsed.warning_signs && parsed.warning_signs.length) {
            html += `<div class="ai-section" style="margin-bottom: 20px; padding: 15px; background: #fff3cd; border-left: 4px solid #f39c12; border-radius: 5px;">`;
            html += `<h4 style="margin-top: 0; color: #f39c12;">⚠️ Warning Signs</h4>`;
            html += `<ul style="margin-left: 20px;">`;
            parsed.warning_signs.forEach(sign => {
                html += `<li style="margin-bottom: 5px;">${sign}</li>`;
            });
            html += `</ul>`;
            html += `</div>`;
        }
        
        if (parsed.root_causes && parsed.root_causes.length) {
            html += `<div class="ai-section" style="margin-bottom: 20px; padding: 15px; background: #f8d7da; border-left: 4px solid #e74c3c; border-radius: 5px;">`;
            html += `<h4 style="margin-top: 0; color: #e74c3c;">🔍 Root Causes</h4>`;
            html += `<ul style="margin-left: 20px;">`;
            parsed.root_causes.forEach(cause => {
                html += `<li style="margin-bottom: 5px;">${cause}</li>`;
            });
            html += `</ul>`;
            html += `</div>`;
        }
        
        if (parsed.preventive_actions && parsed.preventive_actions.length) {
            html += `<div class="ai-section" style="margin-bottom: 20px; padding: 15px; background: #d4edda; border-left: 4px solid #27ae60; border-radius: 5px;">`;
            html += `<h4 style="margin-top: 0; color: #27ae60;">🛡️ Preventive Actions</h4>`;
            html += `<ul style="margin-left: 20px;">`;
            parsed.preventive_actions.forEach(action => {
                html += `<li style="margin-bottom: 5px;">${action}</li>`;
            });
            html += `</ul>`;
            html += `</div>`;
        }
        
        return html || '<p>AI analysis could not be formatted.</p>';
    } catch (e) {
        // If not JSON, display as plain text
        return `<div style="padding: 15px; background: #f8f9fa; border-radius: 5px;">${analysis}</div>`;
    }
}

// Dashboard Functions
async function loadDashboardData() {
    // Load system status - fetch from the dedicated endpoint (root now returns HTML)
    const status = await apiCall('/api/status');
    if (status) {
        document.getElementById('system-status').innerHTML =
            `<i class="fas fa-circle"></i> ${status.app_name} (v${status.version})`;
    }

    // Load monitors count
    const monitors = await apiCall('/api/monitors/');
    if (monitors) {
        document.getElementById('total-monitors').textContent = monitors.count || 0;
        // Update last sync time from most recent monitor sync
        if (monitors.monitors && monitors.monitors.length > 0) {
            const lastSyncMonitor = monitors.monitors
                .filter(m => m.last_sync)
                .sort((a, b) => new Date(b.last_sync) - new Date(a.last_sync))[0];
            if (lastSyncMonitor) {
                document.getElementById('last-sync').textContent = new Date(lastSyncMonitor.last_sync).toLocaleString();
            }
        }
    }

    // Load predictions count
    const predictions = await apiCall('/api/predictions/');
    if (predictions) {
        document.getElementById('active-predictions').textContent = predictions.count || 0;
    }

    // Load reports count
    const reports = await apiCall('/api/reports/');
    if (reports) {
        document.getElementById('total-reports').textContent = reports.count || 0;
    }
}

async function syncMonitors() {
    showNotification('Syncing monitors from Site24x7...', 'info');
    const result = await apiCall('/api/monitors/sync', 'POST');
    if (result) {
        showNotification(`Successfully synced ${result.synced_count} monitors and ${result.rca_fetched_count || 0} RCA records`, 'success');
        addActivityItem(`Synced ${result.synced_count} monitors from Site24x7 with ${result.rca_fetched_count || 0} RCA records`);
        // Update last sync time to now
        const now = new Date();
        document.getElementById('last-sync').textContent = now.toLocaleString();
        loadDashboardData();
        loadMonitors();
    }
}

async function runPredictions() {
    showNotification('Running outage predictions...', 'info');
    const result = await apiCall('/api/predictions/predict-all', 'POST');
    if (result) {
        showNotification(`Predictions completed! Created ${result.predictions_created} predictions`, 'success');
        addActivityItem(`Ran predictions for ${result.predictions_created} monitors`);
        
        // Add a short delay to ensure database writes complete
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        // Reload predictions with fresh data
        loadDashboardData();
        loadPredictions();
    }
}

async function generateReport() {
    showNotification('Generating daily report...', 'info');
    const result = await apiCall('/api/reports/generate-daily', 'POST');
    if (result) {
        showNotification('Daily report generated successfully!', 'success');
        addActivityItem('Generated daily report');
        loadDashboardData();
        loadReports();
    }
}

// Global variables for filtering
let allMonitors = [];
let filteredMonitors = [];

// Monitors Functions
async function loadMonitors(category = '') {
    const tbody = document.getElementById('monitors-tbody');
    tbody.innerHTML = '<tr><td colspan="8" class="loading">Loading monitors...</td></tr>';

    const data = await apiCall('/api/monitors/');
    if (!data || !data.monitors) {
        tbody.innerHTML = '<tr><td colspan="8" class="loading">No monitors found</td></tr>';
        return;
    }

    // Store all monitors globally for filtering
    allMonitors = data.monitors;
    filteredMonitors = data.monitors;
    
    // Populate filter dropdowns
    populateFilterOptions();
    
    // Render the table
    renderMonitorsTable(filteredMonitors);
}

function renderMonitorsTable(monitors) {
    const tbody = document.getElementById('monitors-tbody');
    
    if (!monitors || monitors.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="loading">No monitors match your filters</td></tr>';
        return;
    }

    tbody.innerHTML = monitors.map(monitor => {
        const responseTime = (monitor.response_time_ms && monitor.response_time_ms > 0) ? monitor.response_time_ms + 'ms' : 'N/A';
        const availability = (monitor.availability_percent !== null && monitor.availability_percent !== undefined && monitor.availability_percent > 0) ? monitor.availability_percent.toFixed(2) + '%' : 'N/A';
        const lastSync = monitor.last_sync ? new Date(monitor.last_sync).toLocaleString() : 'Never synced';
        
        // Determine sync status indicator
        let syncIndicator = '✗ Never';
        let syncClass = 'down';
        if (monitor.last_sync) {
            const syncTime = new Date(monitor.last_sync);
            const now = new Date();
            const diff = (now - syncTime) / 1000 / 60; // minutes
            if (diff < 60) {
                syncIndicator = `✓ ${Math.floor(diff)}m ago`;
                syncClass = 'up';
            } else if (diff < 1440) {
                syncIndicator = `⚠ ${Math.floor(diff / 60)}h ago`;
                syncClass = 'warning';
            } else {
                syncIndicator = `✗ ${Math.floor(diff / 1440)}d ago`;
                syncClass = 'down';
            }
        }
        
        return `
        <tr class="clickable-row" onclick="viewMonitorDetails(${monitor.id}, '${(monitor.name || 'Unknown').replace(/'/g, "\\'")}', '${monitor.status || 'unknown'}')">
            <td><strong>${monitor.name || 'Unknown'}</strong></td>
            <td>${(monitor.resource_category || 'other').toUpperCase()}</td>
            <td>${monitor.monitor_type || 'unknown'}</td>
            <td><span class="status-badge status-${monitor.status || 'unknown'}">${(monitor.status || 'unknown').toUpperCase()}</span></td>
            <td>${responseTime}</td>
            <td>${availability}</td>
            <td>
                <div class="sync-status ${syncClass}" title="${lastSync}">
                    ${syncIndicator}
                </div>
            </td>
            <td><button class="btn btn-sm" onclick="event.stopPropagation(); viewMonitorDetails(${monitor.id}, '${(monitor.name || 'Unknown').replace(/'/g, "\\'")}', '${monitor.status || 'unknown'}')">View Details</button></td>
        </tr>
        `;
    }).join('');
}

function filterAndSearchMonitors() {
    const searchTerm = (document.getElementById('monitor-search')?.value || '').toLowerCase();
    const categoryFilter = document.getElementById('category-filter')?.value || '';
    const statusFilter = document.getElementById('status-filter')?.value || '';
    const typeFilter = document.getElementById('type-filter')?.value || '';

    filteredMonitors = allMonitors.filter(monitor => {
        // Search filter - search in name, URL, and type
        const matchesSearch = !searchTerm || 
            (monitor.name && monitor.name.toLowerCase().includes(searchTerm)) ||
            (monitor.url && monitor.url.toLowerCase().includes(searchTerm)) ||
            (monitor.monitor_type && monitor.monitor_type.toLowerCase().includes(searchTerm));

        // Category filter
        const matchesCategory = !categoryFilter || (monitor.resource_category || 'other').toLowerCase() === categoryFilter.toLowerCase();

        // Status filter
        const matchesStatus = !statusFilter || (monitor.status || 'unknown').toLowerCase() === statusFilter.toLowerCase();

        // Type filter
        const matchesType = !typeFilter || (monitor.monitor_type || 'unknown').toLowerCase() === typeFilter.toLowerCase();

        return matchesSearch && matchesCategory && matchesStatus && matchesType;
    });

    renderMonitorsTable(filteredMonitors);
}

function populateFilterOptions() {
    // Populate category filter
    const categorySelect = document.getElementById('category-filter');
    if (categorySelect && allMonitors.length > 0) {
        const categories = [...new Set(allMonitors.map(m => m.resource_category || 'other'))].sort();
        const currentValue = categorySelect.value;
        categorySelect.innerHTML = '<option value="">All Categories</option>' + categories.map(cat => {
            const count = allMonitors.filter(m => (m.resource_category || 'other') === cat).length;
            return `<option value="${cat}">${formatCategoryName(cat)} (${count})</option>`;
        }).join('');
        categorySelect.value = currentValue;
    }

    // Populate type filter
    const typeSelect = document.getElementById('type-filter');
    if (typeSelect && allMonitors.length > 0) {
        const types = [...new Set(allMonitors.map(m => m.monitor_type || 'unknown'))].sort();
        const currentValue = typeSelect.value;
        typeSelect.innerHTML = '<option value="">All Types</option>' + types.map(type => {
            const count = allMonitors.filter(m => (m.monitor_type || 'unknown') === type).length;
            return `<option value="${type}">${formatCategoryName(type)} (${count})</option>`;
        }).join('');
        typeSelect.value = currentValue;
    }
}

async function loadCategoryFilterOptions() {
    const select = document.getElementById('category-filter');
    if (!select) return;

    const data = await apiCall('/api/monitors/summary/by-category');
    if (!data || !data.by_category) {
        select.innerHTML = '<option value="">All Categories</option>';
        return;
    }

    const categories = Object.entries(data.by_category)
        .map(([category, info]) => [category, info.total || 0])
        .sort((a, b) => b[1] - a[1]);
    
    select.innerHTML = '<option value="">All Categories</option>' + categories.map(([category, count]) => {
        return `<option value="${category}">${formatCategoryName(category)} (${count})</option>`;
    }).join('');
}

// Predictions Functions
async function loadPredictions() {
    const tbody = document.getElementById('predictions-tbody');
    tbody.innerHTML = '<tr><td colspan="6" class="loading">Loading predictions...</td></tr>';

    const data = await apiCall('/api/predictions/');
    if (!data || !data.predictions) {
        tbody.innerHTML = '<tr><td colspan="6" class="loading">No predictions found</td></tr>';
        return;
    }

    tbody.innerHTML = data.predictions.map(prediction => {
        const confidence = (prediction.confidence_score !== null && prediction.confidence_score !== undefined) ? (prediction.confidence_score * 100).toFixed(1) + '%' : 'N/A';
        const outageTime = prediction.predicted_outage_time ? new Date(prediction.predicted_outage_time).toLocaleString() : 'N/A';
        const severity = (prediction.severity_level || 'low').toUpperCase();
        const factors = formatContributingFactors(prediction.contributing_factors).substring(0, 50);
        
        return `
        <tr>
            <td>${prediction.monitor_name || 'Unknown'}</td>
            <td>${confidence}</td>
            <td>${outageTime}</td>
            <td><span class="status-badge risk-${prediction.severity_level || 'low'}">${severity}</span></td>
            <td>${factors}</td>
            <td>${prediction.prediction_time ? new Date(prediction.prediction_time).toLocaleString() : 'N/A'}</td>
        </tr>
        `;
    }).join('');
}

// Critical Resources Functions
async function loadCriticalResources() {
    const tbody = document.getElementById('critical-tbody');
    if (!tbody) {
        console.error('Critical resources table body not found');
        return;
    }
    tbody.innerHTML = '<tr><td colspan="7" class="loading">Loading critical resources...</td></tr>';

    const data = await apiCall('/api/predictions/critical-resources');
    if (!data || !data.critical_resources || data.critical_resources.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="loading">No critical resources identified</td></tr>';
        return;
    }

    tbody.innerHTML = data.critical_resources.map(resource => {
        const riskLevel = (resource.risk_level || 'low').toUpperCase();
        const riskScore = (resource.risk_score * 100).toFixed(1);
        const status = (resource.status || 'unknown').toUpperCase();
        const factors = formatContributingFactors(resource.contributing_factors).substring(0, 60);
        const avgResponse = resource.metrics_summary?.avg_response_time || 'N/A';
        const avgAvailability = resource.metrics_summary?.avg_availability || 'N/A';
        
        return `
        <tr class="clickable-row" onclick="viewCriticalResourceDetails(${resource.monitor_id}, '${(resource.monitor_name || 'Unknown').replace(/'/g, "\\'")}', '${resource.status || 'unknown'}')">
            <td><strong>${resource.monitor_name || 'Unknown'}</strong></td>
            <td><span class="status-badge status-${resource.status || 'unknown'}">${status}</span></td>
            <td><span class="risk-score">${riskScore}%</span></td>
            <td><span class="status-badge risk-${resource.risk_level || 'low'}">${riskLevel}</span></td>
            <td>${factors}</td>
            <td>Resp: ${avgResponse !== 'N/A' ? avgResponse.toFixed(2) + 'ms' : 'N/A'} | Avail: ${avgAvailability !== 'N/A' ? avgAvailability.toFixed(2) + '%' : 'N/A'}</td>
            <td><button class="btn btn-sm" onclick="event.stopPropagation(); viewCriticalResourceDetails(${resource.monitor_id}, '${(resource.monitor_name || 'Unknown').replace(/'/g, "\\'")}', '${resource.status || 'unknown'}')">View Details</button></td>
        </tr>
        `;
    }).join('');
}

// Reports Functions
async function loadReports() {
    const tbody = document.getElementById('reports-tbody');
    tbody.innerHTML = '<tr><td colspan="5" class="loading">Loading reports...</td></tr>';

    const data = await apiCall('/api/reports/');
    if (!data || !data.reports) {
        tbody.innerHTML = '<tr><td colspan="5" class="loading">No reports found</td></tr>';
        return;
    }

    tbody.innerHTML = data.reports.map(report => {
        const dateRange = (report.period_start && report.period_end) 
            ? `${new Date(report.period_start).toLocaleDateString()} - ${new Date(report.period_end).toLocaleDateString()}` 
            : 'N/A';
        const created = report.created_at ? new Date(report.created_at).toLocaleString() : 'N/A';
        
        return `
        <tr>
            <td>${(report.report_type || 'unknown').toUpperCase()} Report</td>
            <td>${(report.format_type || 'pdf').toUpperCase()}</td>
            <td>${dateRange}</td>
            <td>${created}</td>
            <td>
                <button class="btn btn-sm" onclick="viewReport(${report.id})">View</button>
                <button class="btn btn-sm btn-secondary" onclick="downloadReport(${report.id})">Download</button>
            </td>
        </tr>
        `;
    }).join('');
}

// new methods for report viewing and monitor details
async function viewReport(id) {
    try {
        const response = await fetch(`${API_BASE}/api/reports/${id}/view`);
        if (!response.ok) {
            throw new Error(`Unable to fetch report (${response.status})`);
        }
        const text = await response.text();
        document.getElementById('modal-body').innerHTML = text;
        document.getElementById('modal').style.display = 'block';
    } catch (error) {
        console.error('Error viewing report:', error);
        showNotification('Error loading report', 'error');
    }
}

function downloadReport(id) {
    // Show download format options
    const format = confirm('Choose download format:\n\nOK = HTML (includes all charts and data)\nCancel = PDF');
    const downloadFormat = format ? 'html' : 'pdf';
    
    try {
        const downloadUrl = `${API_BASE}/api/reports/${id}/download?format=${downloadFormat}`;
        
        // Create a temporary link and trigger download
        const link = document.createElement('a');
        link.href = downloadUrl;
        link.download = `report_${id}_${downloadFormat}`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        showNotification(`Report downloading as ${downloadFormat.toUpperCase()}...`, 'success');
    } catch (error) {
        console.error('Error downloading report:', error);
        showNotification('Error downloading report', 'error');
    }
}

async function viewMonitorDetails(monitorId, monitorName, status) {
    // Use the enhanced view from viewCriticalResourceDetails
    await viewCriticalResourceDetails(monitorId, monitorName, status);
}

async function viewMonitor(id) {
    // Use the enhanced view
    await viewCriticalResourceDetails(id, '', 'unknown');
}

// View Critical Resource Details
async function viewCriticalResourceDetails(monitorId, monitorName, status) {
    // Show loading in modal
    document.getElementById('modal-body').innerHTML = '<div style="text-align: center; padding: 20px;"><i class="fas fa-spinner fa-spin"></i> Loading resource details...</div>';
    document.getElementById('modal').style.display = 'block';
    
    const data = await apiCall(`/api/monitors/${monitorId}/detailed-metrics`);
    let html = `<h2 style="margin-bottom: 10px;">${monitorName}</h2>`;
    
    if (!data) {
        html += `<div class="alert alert-error">Failed to load resource details. Please try again.</div>`;
        document.getElementById('modal-body').innerHTML = html;
        return;
    }

    const monitor = data.monitor;
    const statusColor = getStatusColor(status);
    
    // Summary Section
    html += `<div class="resource-summary" style="margin-bottom: 20px; padding: 15px; background: #f5f5f5; border-radius: 5px; border-left: 4px solid ${statusColor};">`;
    html += `<div style="display: grid; grid-template-columns: 1fr 1fr 1fr 1fr; gap: 15px; margin-bottom: 10px;">`;
    html += `<div><strong style="font-size: 0.85rem; color: #666;">Status</strong><div style="font-size: 1.3rem; color: ${statusColor}; font-weight: bold;">${status}</div></div>`;
    html += `<div><strong style="font-size: 0.85rem; color: #666;">Type</strong><div style="font-size: 1rem;">${monitor.monitor_type || 'unknown'}</div></div>`;
    html += `<div><strong style="font-size: 0.85rem; color: #666;">Threshold (SLA)</strong><div style="font-size: 1rem;">${monitor.threshold || 99.5}%</div></div>`;
    html += `<div><strong style="font-size: 0.85rem; color: #666;">Last Checked</strong><div style="font-size: 0.9rem;">${monitor.last_checked ? new Date(monitor.last_checked).toLocaleString() : 'N/A'}</div></div>`;
    html += `</div>`;
    if (monitor.url) {
        html += `<div><strong>URL:</strong> <a href="${monitor.url}" target="_blank" style="color: #0066cc; text-decoration: none;">${monitor.url}</a></div>`;
    }
    html += `</div>`;

    // Metrics Summary
    if (data.metrics_summary) {
        html += `<h3 style="margin-top: 20px; margin-bottom: 10px; border-bottom: 2px solid #667eea; padding-bottom: 5px;">📊 Metrics Summary</h3>`;
        html += `<div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 15px; margin-bottom: 20px;">`;
        html += `<div style="padding: 10px; background: #f0f7ff; border-radius: 5px;">`;
        html += `<div style="font-size: 0.85rem; color: #666;">Avg Response Time</div>`;
        html += `<div style="font-size: 1.3rem; font-weight: bold; color: #667eea;">${data.metrics_summary.average_response_time_ms ? data.metrics_summary.average_response_time_ms.toFixed(2) + ' ms' : 'N/A'}</div>`;
        html += `</div>`;
        html += `<div style="padding: 10px; background: #f0f7ff; border-radius: 5px;">`;
        html += `<div style="font-size: 0.85rem; color: #666;">Avg Availability</div>`;
        html += `<div style="font-size: 1.3rem; font-weight: bold; color: #667eea;">${data.metrics_summary.average_availability_percent ? data.metrics_summary.average_availability_percent.toFixed(2) + '%' : 'N/A'}</div>`;
        html += `</div>`;
        html += `<div style="padding: 10px; background: #f0f7ff; border-radius: 5px;">`;
        html += `<div style="font-size: 0.85rem; color: #666;">Total Readings</div>`;
        html += `<div style="font-size: 1.3rem; font-weight: bold; color: #667eea;">${data.metrics_summary.total_readings || 0}</div>`;
        html += `</div>`;
        html += `</div>`;
    }

    // Recent Metrics Table
    if (data.recent_metrics && data.recent_metrics.length) {
        html += `<h3 style="margin-top: 20px; margin-bottom: 10px; border-bottom: 2px solid #667eea; padding-bottom: 5px;">⏱️ Recent Metrics (Last 10)</h3>`;
        html += `<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 0.9rem;">`;
        html += `<tr style="background: #f0f7ff; font-weight: bold;">`;
        html += `<th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Timestamp</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Response (ms)</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Availability (%)</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Errors</th>`;
        html += `</tr>`;
        data.recent_metrics.slice(0,10).forEach((m, idx) => {
            const bgColor = idx % 2 === 0 ? 'white' : '#fafafa';
            html += `<tr style="background: ${bgColor};">`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; font-size: 0.85rem;">${new Date(m.timestamp).toLocaleString()}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center; font-weight: 500;">${m.response_time_ms || 0}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center; color: ${(m.availability_percent || 0) > 95 ? '#27ae60' : (m.availability_percent || 0) > 80 ? '#f39c12' : '#e74c3c'}; font-weight: 500;">${(m.availability_percent || 0).toFixed(2)}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center; color: ${(m.error_count || 0) > 0 ? '#e74c3c' : '#27ae60'};">${m.error_count || 0}</td>`;
            html += `</tr>`;
        });
        html += `</table>`;
    }

    // Outage History
    const outageHistory = await fetchOutageHistory(monitorId);
    if (outageHistory && outageHistory.outages && outageHistory.outages.length > 0) {
        html += `<h3 style="margin-top: 20px; margin-bottom: 10px; border-bottom: 2px solid #e74c3c; padding-bottom: 5px;">⚠️ Outage History (Last 30 Days)</h3>`;
        html += `<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 0.9rem;">`;
        html += `<tr style="background: #ffe0e0; font-weight: bold;">`;
        html += `<th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Start Time</th>`;
        html += `<th style="padding: 8px; text-align: left; border: 1px solid #ddd;">End Time</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Duration</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Status</th>`;
        html += `<th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Reason</th>`;
        html += `</tr>`;
        outageHistory.outages.slice(0,10).forEach((outage, idx) => {
            const bgColor = idx % 2 === 0 ? 'white' : '#fafafa';
            const statusColor = outage.status === 'resolved' ? '#27ae60' : outage.status === 'ongoing' ? '#e74c3c' : '#f39c12';
            html += `<tr style="background: ${bgColor};">`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; font-size: 0.85rem;">${new Date(outage.start_time).toLocaleString()}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; font-size: 0.85rem;">${outage.end_time ? new Date(outage.end_time).toLocaleString() : 'Ongoing'}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center;">${outage.duration_minutes ? outage.duration_minutes.toFixed(1) + ' min' : 'N/A'}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center; font-weight: bold; color: ${statusColor};">${(outage.status || 'unknown').toUpperCase()}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; font-size: 0.85rem;">${outage.reason || 'N/A'}</td>`;
            html += `</tr>`;
        });
        html += `</table>`;
    }

    // Predictions
    if (data.predictions && data.predictions.length) {
        html += `<h3 style="margin-top: 20px; margin-bottom: 10px; border-bottom: 2px solid #f39c12; padding-bottom: 5px;">🔮 Active Predictions</h3>`;
        html += `<table style="width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 0.9rem;">`;
        html += `<tr style="background: #fff3cd; font-weight: bold;">`;
        html += `<th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Predicted Time</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Confidence</th>`;
        html += `<th style="padding: 8px; text-align: center; border: 1px solid #ddd;">Severity</th>`;
        html += `<th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Contributing Factors</th>`;
        html += `</tr>`;
        data.predictions.slice(0, 5).forEach((p, idx) => {
            const bgColor = idx % 2 === 0 ? 'white' : '#fafafa';
            html += `<tr style="background: ${bgColor};">`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; font-size: 0.85rem;">${new Date(p.predicted_outage_time).toLocaleString()}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center; font-weight: bold; color: #667eea;">${(p.confidence_score*100).toFixed(1)}%</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; text-align: center; color: ${p.severity_level === 'high' ? '#e74c3c' : p.severity_level === 'medium' ? '#f39c12' : '#27ae60'};">${(p.severity_level || 'low').toUpperCase()}</td>`;
            html += `<td style="padding: 8px; border: 1px solid #ddd; font-size: 0.85rem;">${formatContributingFactors(p.contributing_factors)}</td>`;
            html += `</tr>`;
        });
        html += `</table>`;
    }

    // Recommendations
    if (data.recommendations && data.recommendations.length) {
        html += `<h3 style="margin-top: 20px; margin-bottom: 10px; border-bottom: 2px solid #27ae60; padding-bottom: 5px;">✅ Recommendations</h3>`;
        html += `<ul style="margin-left: 20px; margin-bottom: 20px;">`;
        data.recommendations.forEach(r => { html += `<li style="margin-bottom: 8px;">${r}</li>`; });
        html += `</ul>`;
    }

    // AI Analysis
    if (data.ai_analysis) {
        html += `<h3 style="margin-top: 20px; margin-bottom: 10px; border-bottom: 2px solid #9c27b0; padding-bottom: 5px;">🤖 AI Analysis</h3>`;
        html += formatAIAnalysis(data.ai_analysis);
    }

    document.getElementById('modal-body').innerHTML = html;
    document.getElementById('modal').style.display = 'block';
}

// Helper function to fetch outage history
async function fetchOutageHistory(monitorId) {
    try {
        const data = await apiCall(`/api/monitors/outage-history?monitor_id=${monitorId}&days=30`);
        return data;
    } catch (error) {
        console.log('Error fetching outage history:', error);
        return null;
    }
}

// Helper function to get status color
function getStatusColor(status) {
    const colors = {
        'up': '#27ae60',
        'down': '#e74c3c',
        'critical': '#e74c3c',
        'trouble': '#f39c12',
        'suspended': '#95a5a6',
        'unknown': '#95a5a6'
    };
    return colors[status ? status.toLowerCase() : 'unknown'] || '#95a5a6';
}

// API Call Utility Function
async function apiCall(endpoint, method = 'GET', body = null, tabName = null) {
    try {
        // Determine the current tab if not provided
        if (!tabName) {
            const activeTab = document.querySelector('.tab-content.active');
            if (activeTab) {
                tabName = activeTab.id.replace('-tab', '');
            } else {
                tabName = 'dashboard'; // Default to dashboard
            }
        }

        // Get the abort signal for this tab
        const signal = getTabAbortSignal(tabName);

        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'Cache-Control': 'no-cache, no-store, must-revalidate',
                'Pragma': 'no-cache',
                'Expires': '0'
            },
            signal: signal // Add abort signal
        };

        if (body && (method === 'POST' || method === 'PUT' || method === 'PATCH')) {
            options.body = JSON.stringify(body);
        }

        // Determine the full URL for the request.
        // If the caller passed a full URL already, do not prefix with API_BASE.
        const isAbsoluteUrl = endpoint.startsWith('http://') || endpoint.startsWith('https://');
        let finalEndpoint = isAbsoluteUrl ? endpoint : `${API_BASE}${endpoint}`;

        // Add cache-busting query parameter for GET requests
        if (method === 'GET') {
            const separator = finalEndpoint.includes('?') ? '&' : '?';
            finalEndpoint = `${finalEndpoint}${separator}t=${Date.now()}`;
        }

        const response = await fetch(finalEndpoint, options);

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (contentType && contentType.includes('application/json')) {
            return await response.json();
        } else {
            return await response.text();
        }
    } catch (error) {
        // Don't show error notification for aborted requests
        if (error.name === 'AbortError') {
            console.log(`API call for ${endpoint} was cancelled`);
            return null;
        }
        console.error(`API call failed for ${endpoint}:`, error);
        showNotification(`API Error: ${error.message}`, 'error');
        return null;
    }
}


// Utility Functions
function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;

    // Add to page
    document.body.appendChild(notification);

    // Remove after 3 seconds
    setTimeout(() => {
        document.body.removeChild(notification);
    }, 3000);
}

function addActivityItem(message) {
    const activityLog = document.getElementById('activity-log');
    const item = document.createElement('div');
    item.className = 'activity-item';
    item.innerHTML = `
        <i class="fas fa-info-circle"></i>
        ${message} - ${new Date().toLocaleTimeString()}
    `;

    // Add to top of activity log
    activityLog.insertBefore(item, activityLog.firstChild);

    // Keep only last 10 items
    while (activityLog.children.length > 10) {
        activityLog.removeChild(activityLog.lastChild);
    }
}

function closeModal() {
    document.getElementById('modal').style.display = 'none';
}
// Resources by Category Functions
async function loadResourcesByCategory() {
    const summaryContainer = document.getElementById('category-summary');
    const detailsContainer = document.getElementById('category-details');

    summaryContainer.innerHTML = '<div class="loading" style="grid-column: 1 / -1; text-align: center; padding: 40px;">Loading category summary...</div>';
    detailsContainer.innerHTML = '';

    try {
        // Load category summary
        const summaryData = await apiCall('/api/monitors/summary/by-category');
        const summary = summaryData && summaryData.by_category ? summaryData.by_category : null;
        if (summary) {
            renderCategorySummary(summary);
        } else {
            summaryContainer.innerHTML = '<div class="loading" style="grid-column: 1 / -1; text-align: center; padding: 40px;">No category data available</div>';
        }

        // Load all resources for initial view
        const resourcesData = await apiCall('/api/monitors/');
        if (resourcesData && resourcesData.monitors) {
            renderCategoryDetails(resourcesData.monitors, 'all');
        }
    } catch (error) {
        console.error('Error loading resources by category:', error);
        summaryContainer.innerHTML = '<div class="loading" style="grid-column: 1 / -1; text-align: center; padding: 40px; color: #dc3545;">Error loading category data</div>';
    }
}

function renderCategorySummary(summary) {
    const container = document.getElementById('category-summary');
    const categories = Object.entries(summary);

    if (categories.length === 0) {
        container.innerHTML = '<div class="loading" style="grid-column: 1 / -1; text-align: center; padding: 40px;">No categories found</div>';
        return;
    }

    container.innerHTML = categories.map(([category, data]) => {
        const icon = getCategoryIcon(category);
        const color = getCategoryColor(category);
        const displayName = formatCategoryName(category);
        const total = typeof data === 'number' ? data : (data && data.total ? data.total : 0);

        return `
            <div class="category-card" onclick="filterByCategory(this, '${category}')" style="cursor: pointer; border-left: 4px solid ${color};">
                <div class="category-icon" style="color: ${color}; font-size: 2rem; margin-bottom: 10px;">${icon}</div>
                <h3 style="margin: 0 0 5px 0; color: #495057;">${displayName}</h3>
                <div class="category-count" style="font-size: 1.8rem; font-weight: bold; color: ${color};">${total}</div>
                <div style="font-size: 0.9rem; color: #6c757d;">resources</div>
            </div>
        `;
    }).join('');
}

function renderCategoryDetails(monitors, selectedCategory) {
    const container = document.getElementById('category-details');

    let filteredMonitors = monitors;
    if (selectedCategory && selectedCategory !== 'all') {
        filteredMonitors = monitors.filter(m => (m.resource_category || 'other') === selectedCategory);
    }

    if (filteredMonitors.length === 0) {
        container.innerHTML = '<div style="text-align: center; padding: 40px; color: #6c757d;">No resources found in this category</div>';
        return;
    }

    const categoryName = selectedCategory === 'all' ? 'All Resources' : formatCategoryName(selectedCategory);

    container.innerHTML = `
        <div style="margin-bottom: 20px;">
            <h3 style="margin: 0; color: #495057;">
                <i class="fas fa-list"></i> ${categoryName} (${filteredMonitors.length} resources)
            </h3>
        </div>
        <div class="table-container">
            <table>
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Type</th>
                        <th>Status</th>
                        <th>Response Time</th>
                        <th>Availability</th>
                        <th>Last Synced</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${filteredMonitors.map(monitor => {
                        const responseTime = (monitor.response_time_ms && monitor.response_time_ms > 0) ? monitor.response_time_ms + 'ms' : 'N/A';
                        const availability = (monitor.availability_percent !== null && monitor.availability_percent !== undefined && monitor.availability_percent > 0) ? monitor.availability_percent.toFixed(2) + '%' : 'N/A';
                        const lastSync = monitor.last_sync ? new Date(monitor.last_sync).toLocaleString() : 'Never synced';

                        let syncIndicator = '✗ Never';
                        let syncClass = 'down';
                        if (monitor.last_sync) {
                            const syncTime = new Date(monitor.last_sync);
                            const now = new Date();
                            const diff = (now - syncTime) / 1000 / 60; // minutes
                            if (diff < 60) {
                                syncIndicator = `✓ ${Math.floor(diff)}m ago`;
                                syncClass = 'up';
                            } else if (diff < 1440) {
                                syncIndicator = `⚠ ${Math.floor(diff / 60)}h ago`;
                                syncClass = 'warning';
                            } else {
                                syncIndicator = `✗ ${Math.floor(diff / 1440)}d ago`;
                                syncClass = 'down';
                            }
                        }

                        return `
                        <tr class="clickable-row" onclick="viewMonitorDetails(${monitor.id}, '${(monitor.name || 'Unknown').replace(/'/g, "\\'")}', '${monitor.status || 'unknown'}')">
                            <td><strong>${monitor.name || 'Unknown'}</strong></td>
                            <td>${monitor.monitor_type || 'unknown'}</td>
                            <td><span class="status-badge status-${monitor.status || 'unknown'}">${(monitor.status || 'unknown').toUpperCase()}</span></td>
                            <td>${responseTime}</td>
                            <td>${availability}</td>
                            <td>
                                <div class="sync-status ${syncClass}" title="${lastSync}">
                                    ${syncIndicator}
                                </div>
                            </td>
                            <td><button class="btn btn-sm" onclick="event.stopPropagation(); viewMonitorDetails(${monitor.id}, '${(monitor.name || 'Unknown').replace(/'/g, "\\'")}', '${monitor.status || 'unknown'}')">View Details</button></td>
                        </tr>
                        `;
                    }).join('')}
                </tbody>
            </table>
        </div>
    `;
}

function filterByCategory(card, category) {
    // Update category card styles to show selection
    document.querySelectorAll('.category-card').forEach(c => {
        c.style.opacity = '0.6';
        c.style.transform = 'scale(0.98)';
    });

    // Highlight selected category
    card.style.opacity = '1';
    card.style.transform = 'scale(1)';

    // Load resources for selected category
    apiCall('/api/monitors/').then(data => {
        if (data && data.monitors) {
            renderCategoryDetails(data.monitors, category);
        }
    });
}

function getCategoryIcon(category) {
    const icons = {
        'vm': '🖥️',
        'sql_server': '🗄️',
        'app_service': '🌐',
        'gateway': '🚪',
        'storage': '💾',
        'cache': '⚡',
        'load_balancer': '⚖️',
        'serverless': '☁️',
        'cdn': '🌍',
        'other': '📁'
    };
    return icons[category] || '📁';
}

function getCategoryColor(category) {
    const colors = {
        'vm': '#007bff',
        'sql_server': '#28a745',
        'app_service': '#fd7e14',
        'gateway': '#6f42c1',
        'storage': '#20c997',
        'cache': '#ffc107',
        'load_balancer': '#dc3545',
        'serverless': '#17a2b8',
        'cdn': '#e83e8c',
        'other': '#6c757d'
    };
    return colors[category] || '#6c757d';
}

function formatCategoryName(category) {
    if (!category) return 'Unknown';

    const normalized = category.toLowerCase();
    const special = {
        'vm': 'VM',
        'sql_server': 'SQL Server',
        'app_service': 'App Service',
        'load_balancer': 'Load Balancer',
        'serverless': 'Serverless',
        'cdn': 'CDN'
    };
    if (special[normalized]) return special[normalized];

    return category.split('_').map(word =>
        word.charAt(0).toUpperCase() + word.slice(1)
    ).join(' ');
}
// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    // Load initial data
    loadDashboardData();

    // Set up auto-refresh every 30 seconds
    setInterval(() => {
        if (document.getElementById('dashboard-tab').classList.contains('active')) {
            loadDashboardData();
        }
    }, 30000);
});