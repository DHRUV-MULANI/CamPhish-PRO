// dashboard.js - Web Dashboard for Telegram OSINT Bot
const express = require('express');
const Database = require('better-sqlite3');
const axios = require('axios');
const fs = require('fs');
require('dotenv').config();

const app = express();
const PORT = process.env.DASHBOARD_PORT || 3000;

// ==================== Configuration ====================
const FIREBASE_URL = process.env.FIREBASE_URL || 'https://numdex-default-rtdb.firebaseio.com/.json';
const db = new Database('users.db');

// ==================== Load Raw Data ====================
let MOBILE_DB = {};
let AADHAR_DB = {};
let VEHICLE_DB = {};
let UPI_DB = {};

try {
    const rawData = JSON.parse(fs.readFileSync('raw_data.txt', 'utf8'));
    MOBILE_DB = Object.fromEntries(rawData.mobile_numbers.map(e => [e.number, e]));
    AADHAR_DB = Object.fromEntries(rawData.aadhar_numbers.map(e => [e.aadhar, e]));
    VEHICLE_DB = Object.fromEntries(rawData.vehicle_numbers.map(e => [e.vehicle_number.toUpperCase(), e]));
    UPI_DB = Object.fromEntries(rawData.upi_ids.map(e => [e.upi_id, e]));
    console.log('✅ Loaded raw data successfully');
} catch (error) {
    console.error('❌ Error loading raw_data.txt:', error.message);
}

// Middleware
app.use(express.json());
app.use(express.static('public'));

// ==================== Helper Functions ====================
function normalizePhoneNumber(text) {
    return text.replace(/\D/g, '');
}

function normalizeVehicleNumber(text) {
    return text.replace(/[^A-Za-z0-9]/g, '').toUpperCase();
}

function isPlausibleMobile(digits) {
    if (!/^\d+$/.test(digits)) return false;
    if (digits.length === 10) {
        return ['6', '7', '8', '9'].includes(digits[0]);
    }
    if (digits.length === 12 && digits.startsWith('91')) {
        return ['6', '7', '8', '9'].includes(digits[2]);
    }
    return false;
}

function isPlausibleAadhar(text) {
    return /^\d{12}$/.test(text);
}

function isPlausibleVehicle(text) {
    return /^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{1,4}$/.test(text);
}

function isPlausibleUpi(text) {
    return /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+$/.test(text);
}

function identifyInputType(text) {
    const cleanText = text.trim();
    const digits = normalizePhoneNumber(cleanText);

    if (isPlausibleMobile(digits)) return 'mobile';
    if (isPlausibleAadhar(cleanText)) return 'aadhar';
    if (isPlausibleVehicle(normalizeVehicleNumber(cleanText))) return 'vehicle';
    if (isPlausibleUpi(cleanText)) return 'upi';

    return null;
}

async function getApiConfig() {
    try {
        const response = await axios.get(FIREBASE_URL, { timeout: 10000 });
        return {
            apiKey: response.data?.api_key,
            baseUrl: response.data?.base_url
        };
    } catch (error) {
        console.error('Error fetching API config:', error.message);
        return { apiKey: null, baseUrl: null };
    }
}

async function searchMobileApi(query) {
    try {
        const { apiKey, baseUrl } = await getApiConfig();

        if (!apiKey || !baseUrl) {
            console.error('Failed to retrieve API configuration');
            return null;
        }

        const fullUrl = `${baseUrl}${query}&key=${apiKey}`;
        console.log(`API Search for: ${query.slice(0, 4)}****${query.slice(-3)}`);

        const response = await axios.get(fullUrl, { timeout: 10000 });

        if (response.data?.results && response.data.results.length > 0) {
            console.log(`Found ${response.data.results.length} result(s)`);
            return response.data.results;
        }

        return null;
    } catch (error) {
        console.error('API search error:', error.message);
        return null;
    }
}

// ==================== Routes ====================

app.get('/', (req, res) => {
    res.send(`
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OSINT Search Dashboard</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
        }

        .header {
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
            text-align: center;
        }

        .header h1 {
            color: #667eea;
            margin-bottom: 10px;
        }

        .header p {
            color: #666;
        }

        .search-section {
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
        }

        .search-types {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 25px;
        }

        .search-type-btn {
            padding: 15px;
            border: 2px solid #667eea;
            background: white;
            border-radius: 10px;
            cursor: pointer;
            transition: all 0.3s;
            font-size: 16px;
            font-weight: 600;
            color: #667eea;
        }

        .search-type-btn:hover {
            background: #667eea;
            color: white;
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.3);
        }

        .search-type-btn.active {
            background: #667eea;
            color: white;
        }

        .search-input-group {
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
        }

        .search-input {
            flex: 1;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 16px;
            transition: border-color 0.3s;
        }

        .search-input:focus {
            outline: none;
            border-color: #667eea;
        }

        .search-btn {
            padding: 15px 40px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s;
        }

        .search-btn:hover {
            transform: scale(1.05);
        }

        .search-btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .loading {
            text-align: center;
            padding: 20px;
            color: #667eea;
            font-size: 18px;
        }

        .results-section {
            display: none;
        }

        .results-section.show {
            display: block;
        }

        .result-card {
            background: white;
            padding: 25px;
            border-radius: 15px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
            margin-bottom: 20px;
            animation: slideIn 0.3s ease-out;
        }

        @keyframes slideIn {
            from {
                opacity: 0;
                transform: translateY(20px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .result-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 2px solid #f0f0f0;
        }

        .result-title {
            font-size: 20px;
            font-weight: 700;
            color: #333;
        }

        .result-badge {
            padding: 8px 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 20px;
            font-size: 14px;
            font-weight: 600;
        }

        .result-content {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
        }

        .result-item {
            padding: 12px;
            background: #f8f9fa;
            border-radius: 8px;
        }

        .result-label {
            font-weight: 600;
            color: #667eea;
            margin-bottom: 5px;
            font-size: 14px;
        }

        .result-value {
            color: #333;
            font-size: 16px;
        }

        .no-results {
            text-align: center;
            padding: 40px;
            background: white;
            border-radius: 15px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
        }

        .no-results-icon {
            font-size: 60px;
            margin-bottom: 20px;
        }

        .stats-section {
            background: white;
            padding: 20px;
            border-radius: 15px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
            margin-top: 30px;
        }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
        }

        .stat-card {
            text-align: center;
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 10px;
        }

        .stat-value {
            font-size: 36px;
            font-weight: 700;
            margin-bottom: 10px;
        }

        .stat-label {
            font-size: 14px;
            opacity: 0.9;
        }

        .error-message {
            background: #fff3cd;
            border: 1px solid #ffc107;
            color: #856404;
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔍 OSINT Search Dashboard</h1>
            <p>Advanced Information Retrieval System</p>
        </div>

        <div class="search-section">
            <div class="search-types">
                <button class="search-type-btn" data-type="mobile">📱 Mobile Number</button>
                <button class="search-type-btn" data-type="aadhar">🪪 Aadhar Number</button>
                <button class="search-type-btn" data-type="vehicle">🚗 Vehicle Number</button>
                <button class="search-type-btn" data-type="upi">💳 UPI ID</button>
            </div>

            <div class="search-input-group">
                <input 
                    type="text" 
                    class="search-input" 
                    id="searchQuery" 
                    placeholder="Enter search query..."
                />
                <button class="search-btn" id="searchBtn">Search</button>
            </div>

            <div id="errorMessage" style="display:none" class="error-message"></div>
            <div id="loading" style="display:none" class="loading">
                🔄 Searching...
            </div>
        </div>

        <div class="results-section" id="resultsSection">
            <div id="resultsContainer"></div>
        </div>

        <div class="stats-section">
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-value" id="totalSearches">0</div>
                    <div class="stat-label">Total Searches</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value" id="resultsFound">0</div>
                    <div class="stat-label">Results Found</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value" id="activeUsers">0</div>
                    <div class="stat-label">Active Users</div>
                </div>
            </div>
        </div>
    </div>

    <script>
        let selectedType = null;
        let searchStats = { total: 0, found: 0 };

        // Search type buttons
        document.querySelectorAll('.search-type-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.search-type-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                selectedType = btn.dataset.type;
                
                const placeholders = {
                    mobile: 'Enter 10-digit mobile number (e.g., 9876543210)',
                    aadhar: 'Enter 12-digit Aadhar number',
                    vehicle: 'Enter vehicle number (e.g., MH04AB1234)',
                    upi: 'Enter UPI ID (e.g., user@bank)'
                };
                
                document.getElementById('searchQuery').placeholder = placeholders[selectedType];
            });
        });

        // Search button
        document.getElementById('searchBtn').addEventListener('click', performSearch);
        document.getElementById('searchQuery').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') performSearch();
        });

        async function performSearch() {
            const query = document.getElementById('searchQuery').value.trim();
            const errorDiv = document.getElementById('errorMessage');
            const loadingDiv = document.getElementById('loading');
            const resultsSection = document.getElementById('resultsSection');
            const resultsContainer = document.getElementById('resultsContainer');

            // Hide previous results/errors
            errorDiv.style.display = 'none';
            resultsSection.classList.remove('show');
            resultsContainer.innerHTML = '';

            // Validation
            if (!query) {
                showError('Please enter a search query');
                return;
            }

            // Show loading
            loadingDiv.style.display = 'block';
            document.getElementById('searchBtn').disabled = true;

            try {
                const response = await fetch('/api/search', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ query, type: selectedType })
                });

                const data = await response.json();

                // Hide loading
                loadingDiv.style.display = 'none';
                document.getElementById('searchBtn').disabled = false;

                // Update stats
                searchStats.total++;
                if (data.success && data.results.length > 0) {
                    searchStats.found += data.results.length;
                }
                updateStats();

                // Display results
                if (data.success && data.results.length > 0) {
                    displayResults(data.results, data.type, query);
                } else {
                    showNoResults(query);
                }

            } catch (error) {
                loadingDiv.style.display = 'none';
                document.getElementById('searchBtn').disabled = false;
                showError('Search failed: ' + error.message);
            }
        }

        function displayResults(results, type, query) {
            const resultsContainer = document.getElementById('resultsContainer');
            const resultsSection = document.getElementById('resultsSection');

            results.forEach((result, index) => {
                const card = createResultCard(result, type, query, index + 1, results.length);
                resultsContainer.appendChild(card);
            });

            resultsSection.classList.add('show');
        }

        function createResultCard(result, type, query, index, total) {
            const card = document.createElement('div');
            card.className = 'result-card';

            const header = document.createElement('div');
            header.className = 'result-header';

            const title = document.createElement('div');
            title.className = 'result-title';
            title.textContent = \`🔍 Result for: \${query}\`;

            const badge = document.createElement('div');
            badge.className = 'result-badge';
            badge.textContent = total > 1 ? \`Result \${index} of \${total}\` : 'Match Found';

            header.appendChild(title);
            header.appendChild(badge);
            card.appendChild(header);

            const content = document.createElement('div');
            content.className = 'result-content';

            const fields = getFieldsForType(type, result);
            fields.forEach(field => {
                const item = document.createElement('div');
                item.className = 'result-item';
                item.innerHTML = \`
                    <div class="result-label">\${field.label}</div>
                    <div class="result-value">\${field.value}</div>
                \`;
                content.appendChild(item);
            });

            card.appendChild(content);
            return card;
        }

        function getFieldsForType(type, result) {
            const fieldMaps = {
                mobile: [
                    { label: '📱 Name', value: result.name || 'N/A' },
                    { label: '👨 Father Name', value: result.father_name || 'N/A' },
                    { label: '📧 Email', value: result.email || 'N/A' },
                    { label: '🏠 Address', value: result.address || 'N/A' },
                    { label: '⭕ Circle', value: result.circle || 'N/A' },
                    { label: '📞 Alt Mobile', value: result.alternate_mobile || 'N/A' },
                    { label: '🪪 Aadhar', value: result.aadhar || 'N/A' }
                ],
                aadhar: [
                    { label: '👤 Name', value: result.name || 'N/A' },
                    { label: '🎂 DOB', value: result.dob || 'N/A' },
                    { label: '🚻 Gender', value: result.gender || 'N/A' },
                    { label: '🏠 Address', value: result.address || 'N/A' },
                    { label: '📅 Enrollment Date', value: result.enrollment_date || 'N/A' }
                ],
                vehicle: [
                    { label: '👤 Owner', value: result.owner_name || 'N/A' },
                    { label: '🚗 Model', value: result.model || 'N/A' },
                    { label: '🏭 Manufacturer', value: result.manufacturer || 'N/A' },
                    { label: '📅 Year', value: result.year || 'N/A' },
                    { label: '⛽ Fuel Type', value: result.fuel_type || 'N/A' },
                    { label: '🎨 Color', value: result.color || 'N/A' }
                ],
                upi: [
                    { label: '👤 Name', value: result.name || 'N/A' },
                    { label: '🏦 Bank', value: result.bank || 'N/A' },
                    { label: '💼 Type', value: result.account_type || 'N/A' },
                    { label: '📅 Last Transaction', value: result.last_transaction_date || 'N/A' }
                ]
            };

            return fieldMaps[type] || [];
        }

        function showNoResults(query) {
            const resultsContainer = document.getElementById('resultsContainer');
            const resultsSection = document.getElementById('resultsSection');

            resultsContainer.innerHTML = \`
                <div class="no-results">
                    <div class="no-results-icon">🔍</div>
                    <h2>No Information Found</h2>
                    <p>No results found for: <strong>\${query}</strong></p>
                </div>
            \`;

            resultsSection.classList.add('show');
        }

        function showError(message) {
            const errorDiv = document.getElementById('errorMessage');
            errorDiv.textContent = message;
            errorDiv.style.display = 'block';
        }

        function updateStats() {
            document.getElementById('totalSearches').textContent = searchStats.total;
            document.getElementById('resultsFound').textContent = searchStats.found;
        }

        // Load user stats
        async function loadUserStats() {
            try {
                const response = await fetch('/api/stats');
                const data = await response.json();
                if (data.success) {
                    document.getElementById('activeUsers').textContent = data.users || 0;
                }
            } catch (error) {
                console.error('Failed to load stats:', error);
            }
        }

        // Load stats on page load
        loadUserStats();
    </script>
</body>
</html>
    `);
});

// API endpoint for search
app.post('/api/search', async (req, res) => {
    try {
        const { query, type } = req.body;

        if (!query) {
            return res.json({ success: false, message: 'Query is required' });
        }

        let inputType = type || identifyInputType(query);
        if (!inputType) {
            return res.json({ success: false, message: 'Unable to identify input type' });
        }

        let results = [];
        let lookupKey;

        if (inputType === 'mobile') {
            lookupKey = normalizePhoneNumber(query);
            const apiResults = await searchMobileApi(lookupKey);

            if (apiResults && Array.isArray(apiResults)) {
                results = apiResults;
            } else if (!apiResults) {
                const localRecord = MOBILE_DB[lookupKey];
                if (localRecord) results = [localRecord];
            }
        } else if (inputType === 'aadhar') {
            lookupKey = query;
            const record = AADHAR_DB[lookupKey];
            if (record) results = [record];
        } else if (inputType === 'vehicle') {
            lookupKey = normalizeVehicleNumber(query);
            const record = VEHICLE_DB[lookupKey];
            if (record) results = [record];
        } else if (inputType === 'upi') {
            lookupKey = query.toLowerCase();
            const record = UPI_DB[lookupKey];
            if (record) results = [record];
        }

        res.json({
            success: true,
            results: results,
            type: inputType,
            count: results.length
        });

    } catch (error) {
        console.error('Search error:', error);
        res.json({ success: false, message: error.message });
    }
});

// API endpoint for stats
app.get('/api/stats', (req, res) => {
    try {
        const users = db.prepare('SELECT COUNT(*) as count FROM users').get();
        res.json({
            success: true,
            users: users.count
        });
    } catch (error) {
        res.json({ success: false, message: error.message });
    }
});

// Start server
app.listen(PORT, '0.0.0.0', () => {
    console.log(`
╔════════════════════════════════════════╗
║   OSINT Search Dashboard               ║
║   Server running on port ${PORT}          ║
║   http://localhost:${PORT}                ║
╚════════════════════════════════════════╝
    `);
});

process.on('SIGINT', () => {
    console.log('\n🛑 Shutting down dashboard...');
    db.close();
    process.exit(0);
});
