// bot.js - Telegram OSINT Bot (Node.js version)
const TelegramBot = require('node-telegram-bot-api');
const Database = require('better-sqlite3');
const axios = require('axios');
const fs = require('fs');
const path = require('path');
require('dotenv').config();

// ==================== Configuration ====================
const FIREBASE_URL = process.env.FIREBASE_URL || 'https://numdex-default-rtdb.firebaseio.com/.json';
const BOT_TOKEN = process.env.BOT_TOKEN;
const INITIAL_CREDITS = parseInt(process.env.INITIAL_CREDITS) || 20;
const CREDIT_PER_SEARCH = parseInt(process.env.CREDIT_PER_SEARCH) || 1;
const ADMIN_USER_IDS = (process.env.ADMIN_USER_IDS || '').split(',').map(id => parseInt(id.trim())).filter(id => !isNaN(id));

// ==================== Database Setup ====================
const db = new Database('users.db');

// Create users table if not exists
db.exec(`
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        first_name TEXT,
        credits INTEGER,
        searches_used INTEGER DEFAULT 0,
        searches_today INTEGER DEFAULT 0,
        last_search_date TEXT,
        created_at TEXT,
        last_activity TEXT
    )
`);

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

// ==================== API Functions ====================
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
        console.log(`Attempting API search for query: ${query.slice(0, 4)}****${query.slice(-3)}`);

        const response = await axios.get(fullUrl, { timeout: 10000 });
        console.log(`API Response Status: ${response.status}`);

        if (response.data?.results && response.data.results.length > 0) {
            console.log(`API search successful - found ${response.data.results.length} result(s)`);
            // Return ALL results, not just the first one
            return response.data.results;
        }

        console.log('API search returned no results');
        return null;
    } catch (error) {
        if (error.code === 'ECONNREFUSED' || error.code === 'ETIMEDOUT') {
            console.error('Connection error - API server unreachable:', error.message);
            console.warn('This may be due to network restrictions');
        } else if (error.response?.status === 403) {
            console.error(`HTTP error from API: 403 Forbidden - ${error.response.config.url}`);
        } else {
            console.error('Error performing API search:', error.message);
        }
        return null;
    }
}

// ==================== User Profile Management ====================
class UserProfile {
    constructor(userId, firstName = 'User', credits = INITIAL_CREDITS) {
        this.userId = userId;
        this.firstName = firstName;
        this.credits = credits;
        this.searchesUsed = 0;
        this.searchesToday = 0;
        this.lastSearchDate = new Date().toISOString().split('T')[0];
        this.createdAt = new Date().toISOString();
        this.lastActivity = new Date().toISOString();
    }

    saveToDB() {
        const stmt = db.prepare(`
            INSERT OR REPLACE INTO users 
            (user_id, first_name, credits, searches_used, searches_today, last_search_date, created_at, last_activity)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        `);
        stmt.run(
            this.userId, this.firstName, this.credits, this.searchesUsed,
            this.searchesToday, this.lastSearchDate, this.createdAt, this.lastActivity
        );
    }

    useCredit() {
        if (this.credits > 0) {
            this.credits -= CREDIT_PER_SEARCH;
            this.searchesUsed++;
            this.searchesToday++;
            this.lastActivity = new Date().toISOString();
            this.lastSearchDate = new Date().toISOString().split('T')[0];
            this.saveToDB();
            return true;
        }
        return false;
    }

    addCredits(amount) {
        this.credits += amount;
        this.lastActivity = new Date().toISOString();
        this.saveToDB();
    }
}

function getUserProfile(userId, firstName = 'User') {
    const stmt = db.prepare('SELECT * FROM users WHERE user_id = ?');
    const row = stmt.get(userId);

    if (row) {
        const profile = new UserProfile(row.user_id, row.first_name, row.credits);
        profile.searchesUsed = row.searches_used;
        profile.searchesToday = row.searches_today;
        profile.lastSearchDate = row.last_search_date;
        profile.createdAt = row.created_at;
        profile.lastActivity = row.last_activity;
        return profile;
    }

    const profile = new UserProfile(userId, firstName);
    profile.saveToDB();
    return profile;
}

// ==================== Validation Functions ====================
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

// ==================== Format Record ====================
function formatRecord(inputType, inputValue, record) {
    let lines = [`🔍 Result for: ${inputValue}`];

    switch (inputType) {
        case 'mobile':
            lines.push(`📱 Name: ${record.name || 'N/A'}`);
            lines.push(`👨 Father Name: ${record.father_name || 'N/A'}`);
            lines.push(`📧 Email: ${record.email || 'N/A'}`);
            lines.push(`🏠 Address: ${record.address || 'N/A'}`);
            lines.push(`⭕ Circle: ${record.circle || 'N/A'}`);
            lines.push(`📞 Alt Mobile: ${record.alternate_mobile || 'N/A'}`);
            lines.push(`🪪 Aadhar: ${record.aadhar || 'N/A'}`);
            break;
        case 'aadhar':
            lines.push(`👤 Name: ${record.name || 'N/A'}`);
            lines.push(`🎂 DOB: ${record.dob || 'N/A'}`);
            lines.push(`🚻 Gender: ${record.gender || 'N/A'}`);
            lines.push(`🏠 Address: ${record.address || 'N/A'}`);
            lines.push(`📅 Enrollment Date: ${record.enrollment_date || 'N/A'}`);
            break;
        case 'vehicle':
            lines.push(`👤 Owner: ${record.owner_name || 'N/A'}`);
            lines.push(`🚗 Model: ${record.model || 'N/A'}`);
            lines.push(`🏭 Manufacturer: ${record.manufacturer || 'N/A'}`);
            lines.push(`📅 Year: ${record.year || 'N/A'}`);
            lines.push(`⛽ Fuel Type: ${record.fuel_type || 'N/A'}`);
            lines.push(`🎨 Color: ${record.color || 'N/A'}`);
            break;
        case 'upi':
            lines.push(`👤 Name: ${record.name || 'N/A'}`);
            lines.push(`🏦 Bank: ${record.bank || 'N/A'}`);
            lines.push(`💼 Type: ${record.account_type || 'N/A'}`);
            lines.push(`📅 Last Transaction: ${record.last_transaction_date || 'N/A'}`);
            break;
    }

    return lines.join('\n');
}

// ==================== Keyboard Layouts ====================
function getMainKeyboard(userId) {
    const keyboard = [
        [{ text: '📱 Mobile Number' }, { text: '🪪 Aadhar Number' }],
        [{ text: '🚗 Vehicle Number' }, { text: '💳 UPI ID' }],
        [{ text: '👤 Profile' }]
    ];

    if (ADMIN_USER_IDS.includes(userId)) {
        keyboard.push([{ text: '💳 Admin: Add Credits' }, { text: '👥 Admin: User List' }]);
    }

    return { keyboard, resize_keyboard: true };
}

function getCancelKeyboard() {
    return {
        keyboard: [[{ text: '❌ Cancel' }]],
        resize_keyboard: true
    };
}

// ==================== Bot Initialization ====================
const bot = new TelegramBot(BOT_TOKEN, { polling: true });
const userStates = new Map();

console.log('🤖 Bot started successfully!');

// ==================== Command Handlers ====================
bot.onText(/\/start/, async (msg) => {
    const userId = msg.from.id;
    const firstName = msg.from.first_name || 'User';
    const profile = getUserProfile(userId, firstName);

    await bot.sendMessage(
        userId,
        `🤖 Welcome to the Sahayogi Bot, ${firstName}!\n\n` +
        `💰 You have <b>${profile.credits}</b> credits available.\n\n` +
        `Select the type of search you'd like to perform:`,
        { parse_mode: 'HTML', reply_markup: getMainKeyboard(userId) }
    );
});

bot.onText(/\/addcredits (.+) (.+)/, async (msg, match) => {
    const userId = msg.from.id;

    if (!ADMIN_USER_IDS.includes(userId)) {
        return bot.sendMessage(userId, '❌ Access denied. Admin privileges required.');
    }

    const targetUserId = parseInt(match[1]);
    const amount = parseInt(match[2]);

    if (isNaN(targetUserId) || isNaN(amount)) {
        return bot.sendMessage(
            userId,
            '❌ <b>Invalid input!</b>\n\n' +
            'Both USER_ID and AMOUNT must be valid numbers.\n\n' +
            '<b>Example:</b> /addcredits 123456789 50',
            { parse_mode: 'HTML' }
        );
    }

    if (amount <= 0 || amount > 10000) {
        return bot.sendMessage(userId, '❌ Amount must be between 1 and 10,000.');
    }

    const targetProfile = getUserProfile(targetUserId);
    const oldBalance = targetProfile.credits;
    targetProfile.addCredits(amount);

    await bot.sendMessage(
        userId,
        `✅ <b>Credits Added Successfully!</b>\n\n` +
        `👤 User: ${targetProfile.firstName}\n` +
        `🆔 User ID: ${targetUserId}\n` +
        `➕ Credits Added: <b>+${amount}</b>\n` +
        `💰 Old Balance: ${oldBalance}\n` +
        `💰 New Balance: <b>${targetProfile.credits}</b>`,
        { parse_mode: 'HTML' }
    );
});

// ==================== Message Handler ====================
bot.on('message', async (msg) => {
    if (msg.text?.startsWith('/')) return; // Skip commands

    const userId = msg.from.id;
    const firstName = msg.from.first_name || 'User';
    const text = msg.text?.trim();

    if (!text) return;

    const profile = getUserProfile(userId, firstName);
    const state = userStates.get(userId) || {};

    // Handle button presses
    if (text === '🏠 Main Menu' || text === '❌ Cancel') {
        userStates.delete(userId);
        return bot.sendMessage(
            userId,
            `🤖 Welcome back, ${firstName}!\n\n💰 You have <b>${profile.credits}</b> credits available.\n\nSelect the type of search you'd like to perform:`,
            { parse_mode: 'HTML', reply_markup: getMainKeyboard(userId) }
        );
    }

    if (text === '👤 Profile') {
        const createdDate = new Date(profile.createdAt).toLocaleString();
        const lastActivityDate = new Date(profile.lastActivity).toLocaleString();

        return bot.sendMessage(
            userId,
            `👤 <b>Profile Information</b>\n` +
            `Name: ${profile.firstName}\n` +
            `User ID: ${profile.userId}\n\n` +
            `💰 <b>Credit Information</b>\n` +
            `Current Credits: <b>${profile.credits}</b>\n` +
            `Searches Used: ${profile.searchesUsed}\n` +
            `Searches Today: ${profile.searchesToday}\n\n` +
            `📅 <b>Account Details</b>\n` +
            `Account Created: ${createdDate}\n` +
            `Last Activity: ${lastActivityDate}`,
            { parse_mode: 'HTML', reply_markup: getMainKeyboard(userId) }
        );
    }

    // Handle search type selection
    const searchTypes = {
        '📱 Mobile Number': 'mobile',
        '🪪 Aadhar Number': 'aadhar',
        '🚗 Vehicle Number': 'vehicle',
        '💳 UPI ID': 'upi'
    };

    if (searchTypes[text]) {
        if (profile.credits <= 0) {
            return bot.sendMessage(
                userId,
                '❌ Insufficient credits! Contact admin for additional credits.',
                { reply_markup: getMainKeyboard(userId) }
            );
        }

        userStates.set(userId, { expectedType: searchTypes[text] });
        const prompts = {
            mobile: '📱 Please enter a mobile number (10 digits):',
            aadhar: '🪪 Please enter an Aadhar number (12 digits):',
            vehicle: '🚗 Please enter a vehicle number (e.g., MH04AB1234):',
            upi: '💳 Please enter a UPI ID (e.g., user@bank):'
        };

        return bot.sendMessage(userId, prompts[searchTypes[text]], { reply_markup: getCancelKeyboard() });
    }

    // Handle admin buttons
    if (text === '💳 Admin: Add Credits' && ADMIN_USER_IDS.includes(userId)) {
        return bot.sendMessage(
            userId,
            '💳 Admin: Use /addcredits USER_ID AMOUNT to add credits to users.',
            { reply_markup: getMainKeyboard(userId) }
        );
    }

    if (text === '👥 Admin: User List' && ADMIN_USER_IDS.includes(userId)) {
        const users = db.prepare('SELECT user_id, first_name, credits FROM users ORDER BY last_activity DESC LIMIT 20').all();
        let userList = '👥 User List:\n\n';
        users.forEach(u => {
            userList += `• ${u.first_name} (ID: ${u.user_id}) - Credits: ${u.credits}\n`;
        });
        return bot.sendMessage(userId, userList, { reply_markup: getMainKeyboard(userId) });
    }

    // Handle search input
    await handleSearch(userId, text, profile, state);
});

async function handleSearch(userId, text, profile, state) {
    let inputType = state.expectedType;
    let lookupKey, record, db;

    // If in expected input flow
    if (inputType) {
        // Validate input
        const validations = {
            mobile: () => isPlausibleMobile(normalizePhoneNumber(text)),
            aadhar: () => isPlausibleAadhar(text),
            vehicle: () => isPlausibleVehicle(normalizeVehicleNumber(text)),
            upi: () => isPlausibleUpi(text)
        };

        if (!validations[inputType]()) {
            const errors = {
                mobile: '❌ Invalid mobile number. Please enter a 10-digit Indian mobile number starting with 6-9.',
                aadhar: '❌ Invalid Aadhar number. Please enter a 12-digit number.',
                vehicle: '❌ Invalid vehicle number. Please enter in format like MH04AB1234.',
                upi: '❌ Invalid UPI ID. Please enter in format like user@bank.'
            };
            return bot.sendMessage(userId, errors[inputType], { reply_markup: getCancelKeyboard() });
        }

        userStates.delete(userId);
    } else {
        // Auto-detect input type
        inputType = identifyInputType(text);
        if (!inputType) {
            return bot.sendMessage(
                userId,
                `❌ Unable to identify input type. You have <b>${profile.credits}</b> credits remaining.\n\nPlease select a search type from the buttons below:`,
                { parse_mode: 'HTML', reply_markup: getMainKeyboard(userId) }
            );
        }
    }

    // Check credits before searching
    if (profile.credits <= 0) {
        return bot.sendMessage(
            userId,
            '❌ Insufficient credits! Contact admin for additional credits.',
            { reply_markup: getMainKeyboard(userId) }
        );
    }

    // Perform search
    let records = [];
    if (inputType === 'mobile') {
        lookupKey = normalizePhoneNumber(text);
        const apiResults = await searchMobileApi(lookupKey);

        // API returns array of results or null
        if (apiResults && Array.isArray(apiResults)) {
            records = apiResults;
        } else if (!apiResults) {
            // Fallback to local DB
            const localRecord = MOBILE_DB[lookupKey];
            if (localRecord) records = [localRecord];
        }
    } else if (inputType === 'aadhar') {
        lookupKey = text;
        const record = AADHAR_DB[lookupKey];
        if (record) records = [record];
    } else if (inputType === 'vehicle') {
        lookupKey = normalizeVehicleNumber(text);
        const record = VEHICLE_DB[lookupKey];
        if (record) records = [record];
    } else if (inputType === 'upi') {
        lookupKey = text.toLowerCase();
        const record = UPI_DB[lookupKey];
        if (record) records = [record];
    }

    // Only deduct credits if data found
    if (records.length > 0) {
        if (!profile.useCredit()) {
            return bot.sendMessage(
                userId,
                '❌ Insufficient credits! Contact admin for additional credits.',
                { reply_markup: getMainKeyboard(userId) }
            );
        }

        // Send all results
        for (let i = 0; i < records.length; i++) {
            const record = records[i];
            const response = formatRecord(inputType, text, record);
            const prefix = records.length > 1 ? `📊 Result ${i + 1} of ${records.length}\n\n` : '';

            await bot.sendMessage(
                userId,
                `${prefix}${response}${i === records.length - 1 ? `\n\n💰 Credits remaining: <b>${profile.credits}</b>` : ''}`,
                { parse_mode: 'HTML', reply_markup: i === records.length - 1 ? getMainKeyboard(userId) : undefined }
            );

            // Small delay to avoid flooding
            if (i < records.length - 1) {
                await new Promise(resolve => setTimeout(resolve, 500));
            }
        }
    } else {
        await bot.sendMessage(
            userId,
            `🔍 No information found for ${text}.\n\n💰 Credits NOT deducted. You still have <b>${profile.credits}</b> credits.`,
            { parse_mode: 'HTML', reply_markup: getMainKeyboard(userId) }
        );
    }
}

// Handle errors
bot.on('polling_error', (error) => {
    console.error('Polling error:', error.message);
});

process.on('SIGINT', () => {
    console.log('\n🛑 Bot stopped gracefully');
    db.close();
    process.exit(0);
});
