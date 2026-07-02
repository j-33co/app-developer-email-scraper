// Outreach Suite - Helper Functions & API Interactions

async function apiCall(url, method = 'GET', body = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json'
        }
    };
    if (body) {
        options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    return response.json();
}

// Sync to Supabase
async function triggerSync(credentials = null) {
    const btn = document.getElementById('sync-btn');
    const statusText = document.getElementById('sync-status-text');
    if (!btn) return;

    const originalText = btn.innerHTML;
    btn.innerHTML = `<span class="spinner"></span> Syncing...`;
    btn.disabled = true;

    try {
        const result = await apiCall('/api/sync', 'POST', credentials);
        if (result.ok) {
            statusText.innerText = result.message || 'Synced successfully! ✅';
            // If we have a banner, mark it synced
            const banner = document.getElementById('sync-banner');
            if (banner) {
                banner.classList.add('synced');
                banner.querySelector('.banner-msg').innerText = 'Synced to shared database successfully!';
                const inlineSyncBtn = banner.querySelector('button');
                if (inlineSyncBtn) inlineSyncBtn.style.display = 'none';
            }
            if (credentials) {
                // If it was a credential prompt sync, reload the page
                location.reload();
            }
        } else {
            if (result.needs_setup) {
                // Open credential modal
                showSyncModal();
            } else {
                alert(result.message || 'Sync failed. Please check your credentials.');
            }
        }
    } catch (e) {
        alert('Sync error: ' + e.message);
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

function showSyncModal() {
    // Check if modal already exists
    let modal = document.getElementById('sync-modal');
    if (modal) {
        modal.style.display = 'flex';
        return;
    }

    modal = document.createElement('div');
    modal.id = 'sync-modal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
        <div class="modal-content" style="max-width: 550px;">
            <div class="modal-header">
                <h3 style="color: var(--warning); display: flex; align-items: center; gap: 0.5rem;">
                    🔄 Share Database Setup
                </h3>
                <button onclick="document.getElementById('sync-modal').style.display='none'" class="btn btn-secondary" style="padding: 0.25rem 0.5rem; border: none; background: transparent; font-size: 1.25rem;">✕</button>
            </div>
            
            <div style="background-color: rgba(59, 130, 246, 0.1); border-left: 4px solid var(--accent); padding: 1rem; border-radius: 0.25rem; margin-bottom: 1.5rem; font-size: 0.9rem; line-height: 1.5;">
                <p style="margin-bottom: 0.5rem; font-weight: 600; color: var(--text-primary);"> Everything is working! Your app is NOT broken.</p>
                <p style="color: var(--text-secondary); margin-bottom: 0.5rem;">All your scraped leads are safely saved <strong>locally on your Mac</strong>. You can scrape and send emails normaly.</p>
                <p style="color: var(--text-secondary);">However, <strong>your partner won't be able to see your leads</strong> yet. To sync up, please contact your partner to get the Supabase database keys and paste them below.</p>
            </div>

            <div class="form-group">
                <label>Supabase Project URL</label>
                <input type="text" id="modal-sb-url" placeholder="https://xxxxxx.supabase.co" />
            </div>
            <div class="form-group">
                <label>Supabase Anon Key</label>
                <input type="password" id="modal-sb-key" placeholder="eyJhbGciOi..." />
            </div>
            <div style="display: flex; gap: 1rem; justify-content: flex-end; margin-top: 1.5rem;">
                <button onclick="document.getElementById('sync-modal').style.display='none'" class="btn btn-secondary">Close & Keep Local</button>
                <button onclick="saveAndSync()" class="btn">Save & Sync with Partner</button>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
}

async function saveAndSync() {
    const url = document.getElementById('modal-sb-url').value.strip ? document.getElementById('modal-sb-url').value.strip() : document.getElementById('modal-sb-url').value.trim();
    const key = document.getElementById('modal-sb-key').value.strip ? document.getElementById('modal-sb-key').value.strip() : document.getElementById('modal-sb-key').value.trim();
    
    if (!url || !key) {
        alert('Please fill out both URL and Key');
        return;
    }

    document.getElementById('sync-modal').style.display = 'none';
    await triggerSync({ url, key });
}

// Scrape Leads
async function runScrape(event) {
    if (event) event.preventDefault();
    const keyword = document.getElementById('search-keyword').value.trim();
    const platform = document.getElementById('search-platform').value;
    const limit = document.getElementById('search-limit').value;
    const resultsDiv = document.getElementById('scrape-results');
    const loadingDiv = document.getElementById('scrape-loading');
    const formBtn = document.getElementById('scrape-btn');

    if (!keyword) {
        alert('Please enter a keyword');
        return;
    }

    resultsDiv.innerHTML = '';
    loadingDiv.style.display = 'block';
    formBtn.disabled = true;

    try {
        const res = await apiCall('/api/scrape', 'POST', { keyword, platform, limit });
        loadingDiv.style.display = 'none';
        
        if (res.ok && res.results.length > 0) {
            let html = `
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
                    <h3>Scraped Leads (${res.results.length})</h3>
                    <button class="btn btn-success" onclick="saveSelectedLeads()">Add Selected to List</button>
                </div>
                <table id="leads-results-table">
                    <thead>
                        <tr>
                            <th width="40"><input type="checkbox" id="select-all-scraped" onchange="toggleSelectAllScraped(this)"></th>
                            <th>App Name</th>
                            <th>Developer</th>
                            <th>Email</th>
                            <th>Platform</th>
                            <th>Rating</th>
                        </tr>
                    </thead>
                    <tbody>
            `;
            
            res.results.forEach((lead, idx) => {
                const checked = lead.email ? 'checked' : '';
                const disabled = lead.email ? '' : 'disabled';
                html += `
                    <tr data-lead='${JSON.stringify(lead).replace(/'/g, "&apos;")}'>
                        <td><input type="checkbox" class="lead-select-chk" ${checked} ${disabled}></td>
                        <td><strong>${lead.app_name}</strong></td>
                        <td>${lead.developer_name}</td>
                        <td>${lead.email ? lead.email : '<span style="color: var(--text-muted);">No email found</span>'}</td>
                        <td><span class="badge ${lead.platform === 'App Store' ? 'badge-sent' : 'badge-booked'}">${lead.platform}</span></td>
                        <td>${lead.rating ? lead.rating.toFixed(1) : 'N/A'} ⭐</td>
                    </tr>
                `;
            });
            
            html += `</tbody></table>`;
            resultsDiv.innerHTML = html;
        } else {
            resultsDiv.innerHTML = `<p style="text-align: center; color: var(--text-secondary); padding: 2rem;">No apps or developer emails found for "${keyword}". Try another keyword.</p>`;
        }
    } catch (e) {
        loadingDiv.style.display = 'none';
        resultsDiv.innerHTML = `<p style="color: var(--danger);">Scraping error: ${e.message}</p>`;
    } finally {
        formBtn.disabled = false;
    }
}

function toggleSelectAllScraped(masterChk) {
    const chks = document.querySelectorAll('.lead-select-chk');
    chks.forEach(chk => {
        if (!chk.disabled) {
            chk.checked = masterChk.checked;
        }
    });
}

async function saveSelectedLeads() {
    const rows = document.querySelectorAll('#leads-results-table tbody tr');
    const selectedLeads = [];
    
    rows.forEach(row => {
        const chk = row.querySelector('.lead-select-chk');
        if (chk && chk.checked) {
            const leadData = JSON.parse(row.getAttribute('data-lead'));
            selectedLeads.push(leadData);
        }
    });

    if (selectedLeads.length === 0) {
        alert('Please select at least one lead with an email address.');
        return;
    }

    try {
        const res = await apiCall('/api/leads', 'POST', selectedLeads);
        if (res.ok) {
            alert(`Added ${res.added} new leads successfully! ✅`);
            // Clear or redirect
            window.location.href = '/compose';
        } else {
            alert('Failed to save leads.');
        }
    } catch (e) {
        alert('Error: ' + e.message);
    }
}
