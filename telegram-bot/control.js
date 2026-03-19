// control.js - Flask Control Panel in Node.js with Express
const express = require('express');
const { spawn, exec } = require('child_process');
const path = require('path');
const fs = require('fs');

const app = express();
const PORT = process.env.PORT || 5000;

// Middleware
app.use(express.json());
app.use(express.static('public'));
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'templates'));

// Global variables to track bot process
let botProcess = null;
let botStatus = 'stopped'; // stopped, running, error
let botOutput = [];
const MAX_OUTPUT_LINES = 100;

// ==================== Helper Functions ====================

function logMessage(message) {
    const timestamp = new Date().toISOString().replace('T', ' ').substring(0, 19);
    const logEntry = `[${timestamp}] ${message}`;
    botOutput.push(logEntry);
    console.log(message);

    // Keep only last MAX_OUTPUT_LINES
    if (botOutput.length > MAX_OUTPUT_LINES) {
        botOutput = botOutput.slice(-MAX_OUTPUT_LINES);
    }
}

function findNodeExecutable() {
    // Return the current Node.js executable
    return process.execPath;
}

async function setupEnvironment() {
    const scriptDir = __dirname;
    const packageJsonPath = path.join(scriptDir, 'package.json');
    const nodeModulesPath = path.join(scriptDir, 'node_modules');

    // Check if node_modules exists and has required packages
    if (fs.existsSync(nodeModulesPath)) {
        try {
            require.resolve('node-telegram-bot-api');
            require.resolve('better-sqlite3');
            require.resolve('axios');
            logMessage('✅ Node modules ready');
            return true;
        } catch (error) {
            logMessage('⚠️ Some packages missing, reinstalling...');
        }
    }

    // Install dependencies
    logMessage('📦 Installing npm dependencies...');
    return new Promise((resolve) => {
        const npm = spawn('npm', ['install'], {
            cwd: scriptDir,
            stdio: 'pipe'
        });

        npm.stdout.on('data', (data) => {
            logMessage(data.toString().trim());
        });

        npm.stderr.on('data', (data) => {
            logMessage(data.toString().trim());
        });

        npm.on('close', (code) => {
            if (code === 0) {
                logMessage('✅ Dependencies installed successfully');
                resolve(true);
            } else {
                logMessage(`❌ npm install failed with code ${code}`);
                resolve(false);
            }
        });
    });
}

// ==================== Bot Process Management ====================

async function startBot() {
    try {
        // Stop any existing process
        stopBot();

        // Wait for previous process to terminate
        await new Promise(resolve => setTimeout(resolve, 500));

        // Setup environment
        const envReady = await setupEnvironment();
        if (!envReady) {
            logMessage('❌ Failed to setup environment');
            botStatus = 'error';
            return;
        }

        // Find Node.js executable
        const nodeExe = findNodeExecutable();
        logMessage(`🔍 Using Node.js: ${nodeExe}`);

        // Start bot process
        logMessage('🚀 Starting bot...');
        botProcess = spawn(nodeExe, ['bot.js'], {
            cwd: __dirname,
            env: { ...process.env, NODE_ENV: 'production' },
            stdio: 'pipe'
        });

        botStatus = 'running';

        // Handle stdout
        botProcess.stdout.on('data', (data) => {
            const lines = data.toString().split('\n');
            lines.forEach(line => {
                if (line.trim()) {
                    logMessage(line.trim());
                }
            });
        });

        // Handle stderr
        botProcess.stderr.on('data', (data) => {
            const lines = data.toString().split('\n');
            lines.forEach(line => {
                if (line.trim()) {
                    logMessage(line.trim());
                }
            });
        });

        // Handle process exit
        botProcess.on('exit', (code, signal) => {
            if (code !== 0 && code !== null) {
                botStatus = 'error';
                logMessage(`Bot process ended with return code: ${code}`);
            } else if (signal) {
                logMessage(`Bot process ended with signal: ${signal}`);
            }
            botProcess = null;
        });

        // Handle errors
        botProcess.on('error', (error) => {
            botStatus = 'error';
            logMessage(`Error starting bot: ${error.message}`);
            botProcess = null;
        });

    } catch (error) {
        botStatus = 'error';
        logMessage(`Error in startBot: ${error.message}`);
    }
}

function stopBot() {
    if (botProcess && !botProcess.killed) {
        try {
            logMessage('🛑 Stopping bot...');

            // Try graceful shutdown first
            botProcess.kill('SIGTERM');

            // Force kill after 5 seconds if still running
            setTimeout(() => {
                if (botProcess && !botProcess.killed) {
                    logMessage('⚠️ Force killing bot process...');
                    botProcess.kill('SIGKILL');
                }
            }, 5000);

        } catch (error) {
            logMessage(`Error stopping bot: ${error.message}`);
        }
    }
    botStatus = 'stopped';
}

// ==================== Routes ====================

app.get('/', (req, res) => {
    res.render('index');
});

app.get('/status', (req, res) => {
    res.json({
        status: botStatus,
        output: botOutput.slice(-20).join('\n')
    });
});

app.post('/start', async (req, res) => {
    await startBot();
    res.json({ status: 'started' });
});

app.post('/stop', (req, res) => {
    stopBot();
    res.json({ status: 'stopped' });
});

app.post('/restart', async (req, res) => {
    stopBot();
    await new Promise(resolve => setTimeout(resolve, 1000));
    await startBot();
    res.json({ status: 'restarted' });
});

// ==================== Server Start ====================

app.listen(PORT, '0.0.0.0', () => {
    console.log(`
╔════════════════════════════════════════╗
║   Telegram Bot Control Panel          ║
║   Server running on port ${PORT}          ║
║   http://localhost:${PORT}                ║
╚════════════════════════════════════════╝
    `);
});

// Graceful shutdown
process.on('SIGINT', () => {
    console.log('\n🛑 Shutting down control panel...');
    stopBot();
    process.exit(0);
});

process.on('SIGTERM', () => {
    console.log('\n🛑 Shutting down control panel...');
    stopBot();
    process.exit(0);
});
