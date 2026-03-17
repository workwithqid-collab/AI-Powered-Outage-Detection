/**
 * Root Cause Analysis (RCA) Frontend Module
 * Handles RCA data display, formatting, and user interactions
 * Follows SOLID principles: Single Responsibility for RCA UI
 */

// Enhanced RCA display in monitor details
async function loadMonitorRCAData(monitor_id) {
    try {
        showNotification('Loading RCA data...', 'info');
        
        // Fetch latest RCA
        const rcaResponse = await apiCall(`/api/rca/monitor/${monitor_id}/latest`);
        if (!rcaResponse) {
            document.getElementById('rca-section').innerHTML = '<p style="color: #888; text-align: center;">Failed to load RCA data</p>';
            return;
        }

        const rca = rcaResponse.rca;
        const lastSync = rcaResponse.last_sync;

        let rcaHTML = `
            <div class="rca-header">
                <h3>📋 Root Cause Analysis (RCA)</h3>
                <div class="last-sync-info">
                    <i class="fas fa-sync-alt"></i> Last Synced: ${lastSync ? new Date(lastSync).toLocaleString() : 'Never'}
                </div>
            </div>
        `;

        if (!rca) {
            rcaHTML += '<p style="color: #888; text-align: center; padding: 20px;">No RCA data available for this monitor yet.</p>';
        } else {
            rcaHTML += buildRCADetailView(rca);
            
            // Load RCA history
            const historyResponse = await apiCall(`/api/rca/monitor/${monitor_id}/history?limit=5`);
            if (historyResponse && historyResponse.rcas && historyResponse.rcas.length > 1) {
                rcaHTML += `
                    <div class="rca-history">
                        <h4>📌 RCA History (Last 5 Incidents)</h4>
                        ${buildRCAHistoryView(historyResponse.rcas)}
                    </div>
                `;
            }

            // Load recurring issues
            const recurringResponse = await apiCall(`/api/rca/monitor/${monitor_id}/recurring-issues?days=30`);
            if (recurringResponse && recurringResponse.recurring_patterns && recurringResponse.recurring_patterns.length > 0) {
                rcaHTML += `
                    <div class="rca-patterns">
                        <h4>🔄 Recurring Issues (Last 30 Days)</h4>
                        ${buildRecurringPatternsView(recurringResponse.recurring_patterns)}
                    </div>
                `;
            }
        }

        document.getElementById('rca-section').innerHTML = rcaHTML;
        showNotification('RCA data loaded successfully', 'success');

    } catch (error) {
        console.error('Error loading RCA data:', error);
        document.getElementById('rca-section').innerHTML = `<p style="color: #d32f2f;">Error: ${error.message}</p>`;
        showNotification('Error loading RCA data', 'error');
    }
}

function buildRCADetailView(rca) {
    const severityClass = `severity-${(rca.severity || 'medium').toLowerCase()}`;
    const categoryIcon = getRCACategoryIcon(rca.root_cause_category);

    return `
        <div class="rca-detail-container">
            <!-- Incident Overview -->
            <div class="rca-section-card">
                <h4>🚨 Incident Overview</h4>
                <div class="rca-grid">
                    <div class="rca-item">
                        <label>Incident Type:</label>
                        <span>${rca.incident_type || 'N/A'}</span>
                    </div>
                    <div class="rca-item">
                        <label>Severity:</label>
                        <span class="${severityClass}">${(rca.severity || 'Medium').toUpperCase()}</span>
                    </div>
                    <div class="rca-item">
                        <label>Status:</label>
                        <span class="status-badge status-${rca.status || 'unknown'}">${(rca.status || 'Unknown').toUpperCase()}</span>
                    </div>
                    <div class="rca-item">
                        <label>Duration:</label>
                        <span>${rca.duration_minutes ? rca.duration_minutes.toFixed(2) + ' minutes' : 'N/A'}</span>
                    </div>
                </div>
            </div>

            <!-- Timeline -->
            <div class="rca-section-card">
                <h4>⏱️ Timeline</h4>
                <div class="rca-timeline">
                    <div class="timeline-item">
                        <i class="fas fa-play-circle" style="color: #1976d2;"></i>
                        <div>
                            <strong>Started:</strong> ${rca.start_time ? new Date(rca.start_time).toLocaleString() : 'N/A'}
                        </div>
                    </div>
                    <div class="timeline-item">
                        <i class="fas fa-stop-circle" style="color: ${rca.end_time ? '#4caf50' : '#ff9800'};"></i>
                        <div>
                            <strong>Ended:</strong> ${rca.end_time ? new Date(rca.end_time).toLocaleString() : 'Ongoing'}
                        </div>
                    </div>
                </div>
            </div>

            <!-- Root Cause Analysis -->
            <div class="rca-section-card root-cause-section">
                <h4>${categoryIcon} Root Cause</h4>
                <div class="rca-root-cause">
                    <div class="cause-category">
                        <strong>Category:</strong> 
                        <span class="cause-badge">${rca.root_cause_category || 'Unknown'}</span>
                    </div>
                    <div class="cause-description">
                        <strong>Description:</strong>
                        <p>${rca.root_cause_description || 'No description available'}</p>
                    </div>
                </div>
            </div>

            <!-- Contributing Factors -->
            <div class="rca-section-card">
                <h4>⚠️ Contributing Factors</h4>
                <ul class="factors-list">
                    ${(rca.contributing_factors || []).map(factor => 
                        `<li><i class="fas fa-arrow-right"></i> ${factor}</li>`
                    ).join('') || '<li style="color: #888;">No factors identified</li>'}
                </ul>
            </div>

            <!-- Impact Analysis -->
            <div class="rca-section-card impact-section">
                <h4>💥 Impact Analysis</h4>
                <div class="impact-metrics">
                    <div class="impact-item">
                        <span class="metric-label">Affected Users:</span>
                        <span class="metric-value">${rca.affected_users_count || 0}</span>
                    </div>
                    <div class="impact-item">
                        <span class="metric-label">Failed API Calls:</span>
                        <span class="metric-value">${rca.api_calls_failed || 0}</span>
                    </div>
                    <div class="impact-item">
                        <span class="metric-label">Error Rate:</span>
                        <span class="metric-value">${rca.error_rate_percent ? rca.error_rate_percent.toFixed(2) + '%' : 'N/A'}</span>
                    </div>
                    <div class="impact-item">
                        <span class="metric-label">Affected Services:</span>
                        <span class="metric-value">${Array.isArray(rca.affected_services) ? rca.affected_services.join(', ') : (rca.affected_services || 'N/A')}</span>
                    </div>
                </div>
            </div>

            <!-- Peak Metrics During Incident -->
            <div class="rca-section-card metrics-section">
                <h4>📊 Peak Metrics During Incident</h4>
                <div class="metrics-grid">
                    <div class="metric-card">
                        <label>Peak CPU:</label>
                        <span>${rca.peak_cpu_usage ? rca.peak_cpu_usage + '%' : 'N/A'}</span>
                    </div>
                    <div class="metric-card">
                        <label>Peak Memory:</label>
                        <span>${rca.peak_memory_usage ? rca.peak_memory_usage + '%' : 'N/A'}</span>
                    </div>
                    <div class="metric-card">
                        <label>Peak Response Time:</label>
                        <span>${rca.peak_response_time_ms ? rca.peak_response_time_ms + 'ms' : 'N/A'}</span>
                    </div>
                    <div class="metric-card">
                        <label>Min Availability:</label>
                        <span>${rca.min_availability_percent ? rca.min_availability_percent.toFixed(2) + '%' : 'N/A'}</span>
                    </div>
                </div>
            </div>

            <!-- Resolution -->
            <div class="rca-section-card resolution-section">
                <h4>✅ Resolution</h4>
                <div class="resolution-details">
                    <strong>Resolution Steps:</strong>
                    <ol class="resolution-list">
                        ${(rca.resolution_steps || []).map(step => 
                            `<li>${step}</li>`
                        ).join('') || '<li style="color: #888;">No steps recorded</li>'}
                    </ol>
                    ${rca.resolved_by ? `<p><strong>Resolved By:</strong> ${rca.resolved_by}</p>` : ''}
                    ${rca.resolution_notes ? `<p><strong>Notes:</strong> ${rca.resolution_notes}</p>` : ''}
                </div>
            </div>

            <!-- Preventive Actions -->
            <div class="rca-section-card preventive-section">
                <h4>🛡️ Preventive Actions</h4>
                <ul class="preventive-list">
                    ${(rca.preventive_actions || []).map(action => 
                        `<li><i class="fas fa-shield-alt"></i> ${action}</li>`
                    ).join('') || '<li style="color: #888;">No preventive actions identified</li>'}
                </ul>
            </div>

            <!-- Recurring Status -->
            ${rca.is_recurring ? `
                <div class="rca-section-card recurring-warning">
                    <h4>⚡ Recurring Issue Alert</h4>
                    <p style="color: #ff6f00;">This issue has occurred multiple times. Consider prioritizing preventive measures.</p>
                </div>
            ` : ''}
        </div>
    `;
}

function buildRCAHistoryView(rcas) {
    return `
        <div class="rca-history-list">
            ${rcas.map((rca, index) => `
                <div class="rca-history-item severity-${(rca.severity || 'medium').toLowerCase()}">
                    <div class="history-item-header">
                        <span class="history-item-number">#${index + 1}</span>
                        <span class="history-item-type">${rca.incident_type || 'N/A'}</span>
                        <span class="history-item-time">${rca.start_time ? new Date(rca.start_time).toLocaleDateString() : 'N/A'}</span>
                    </div>
                    <div class="history-item-cause">${rca.root_cause_category || 'Unknown'}: ${rca.root_cause_description || 'N/A'}</div>
                    <div class="history-item-duration">${rca.duration_minutes ? rca.duration_minutes.toFixed(2) + ' min' : 'N/A'}</div>
                </div>
            `).join('')}
        </div>
    `;
}

function buildRecurringPatternsView(patterns) {
    return `
        <div class="recurring-patterns-list">
            ${patterns.map(pattern => `
                <div class="pattern-card">
                    <div class="pattern-header">
                        <span class="pattern-cause">${pattern.root_cause}</span>
                        <span class="pattern-frequency">${pattern.frequency} times</span>
                    </div>
                    <div class="pattern-metrics">
                        <div>Avg Duration: ${pattern.avg_duration_minutes.toFixed(2)} min</div>
                    </div>
                    ${pattern.recent_incidents && pattern.recent_incidents.length > 0 ? `
                        <div class="recent-incidents">
                            <strong>Recent:</strong>
                            ${pattern.recent_incidents.map(inc => 
                                `<div>${new Date(inc.start_time).toLocaleDateString()}</div>`
                            ).join('')}
                        </div>
                    ` : ''}
                </div>
            `).join('')}
        </div>
    `;
}

function getRCACategoryIcon(category) {
    const icons = {
        'db_issue': '🗄️',
        'network': '🌐',
        'resource_exhaustion': '💾',
        'app_error': '⚠️',
        'config': '⚙️',
        'third_party': '🔗'
    };
    return icons[category] || '❓';
}

// Export for use in main app.js
window.RCAModule = {
    loadMonitorRCAData,
    buildRCADetailView,
    buildRCAHistoryView,
    buildRecurringPatternsView
};
