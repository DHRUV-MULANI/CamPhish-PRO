# Telegram OSINT Bot - Node.js Version

## Overview

This is the **Node.js/JavaScript** implementation of the Telegram OSINT Bot, converted from the original Python version. Both versions offer identical functionality.

## Files

### Core Files
- **`bot.js`** - Main Telegram bot (Node.js version of `bot.py`)
- **`control.js`** - Control panel web server (Node.js version of `control.py`)
- **`package.json`** - Node.js dependencies configuration
- **`raw_data.txt`** - Database file (shared with Python version)
- **`users.db`** - SQLite database (shared with Python version)

### Python Files (Original)
- **`bot.py`** - Python version of the bot
- **`control.py`** - Python version of the control panel

## Features

Both JavaScript and Python versions have:
- ✅ Telegram bot with credit system
- ✅ Multi-type search (Mobile, Aadhar, Vehicle, UPI)
- ✅ Admin credit management
- ✅ API integration with fallback to local database
- ✅ SQLite database for user management
- ✅ Web control panel for bot management
- ✅ Automatic dependency installation

## Installation

### Prerequisites
- Node.js 14+ and npm
- SQLite3

### Quick Start

1. **Install dependencies:**
   ```bash
   npm install
   ```

2. **Set environment variable (optional):**
   ```bash
   # Create .env file
   echo "BOT_TOKEN=your_bot_token_here" > .env
   ```

3. **Run the bot:**
   ```bash
   # Option 1: Run bot directly
   npm start

   # Option 2: Run with control panel
   npm run control
   ```

## Running the Bot

### Method 1: Direct Bot Execution
```bash
node bot.js
```
Bot starts and runs in the terminal. Press `Ctrl+C` to stop.

### Method 2: Web Control Panel
```bash
node control.js
```
Then open browser to `http://localhost:5000` to manage the bot.

### Method 3: Development Mode (with auto-reload)
```bash
npm run dev
```
Bot automatically restarts when you edit `bot.js`.

## Control Panel Features

Access at `http://localhost:5000`

- **Start Bot** - Launch the bot process
- **Stop Bot** - Gracefully stop the bot
- **Restart Bot** - Restart the bot
- **Status Monitor** - Real-time bot output and status
- **Auto-Install** - Automatically installs missing npm packages

## Configuration

### Bot Token
Set your bot token in one of these ways:

1. **Environment variable:**
   ```bash
   export BOT_TOKEN="your_token_here"
   ```

2. **`.env` file:**
   ```
   BOT_TOKEN=your_token_here
   ```

3. **Hardcoded (not recommended):**
   Edit `bot.js` line 9

### Admin Users
Edit `bot.js` line 13:
```javascript
const ADMIN_USER_IDS = [1979065053, 8437274868];
```

### API Configuration
API settings are fetched from Firebase:
```
https://numdex-default-rtdb.firebaseio.com/.json
```

## Comparison: JavaScript vs Python

| Feature | JavaScript (bot.js) | Python (bot.py) |
|---------|-------------------|----------------|
| Runtime | Node.js | Python 3.7+ |
| Telegram Library | node-telegram-bot-api | python-telegram-bot |
| Web Server | Express | Flask |
| Database | better-sqlite3 | sqlite3 |
| HTTP Client | axios | requests |
| Dependencies | npm | pip |
| Async | Native async/await | asyncio |
| Performance | ⚡ Faster for I/O | 📊 Better for data processing |

## Dependencies

Automatically installed via `npm install`:

- **node-telegram-bot-api** - Telegram bot framework
- **better-sqlite3** - Fast SQLite database
- **axios** - HTTP client for API calls
- **express** - Web server for control panel
- **ejs** - Template engine
- **dotenv** - Environment variable management

## Bot Commands

### User Commands
- `/start` - Initialize bot and show main menu

### Admin Commands (Admin users only)
- `/addcredits USER_ID AMOUNT` - Add credits to a user

Example:
```
/addcredits 123456789 50
```

## Directory Structure

```
telegram-bot/
├── bot.js              # Node.js bot (new)
├── control.js          # Node.js control panel (new)
├── package.json        # Node.js dependencies (new)
├── bot.py              # Python bot (original)
├── control.py          # Python control panel (original)
├── requirements.txt    # Python dependencies (original)
├── raw_data.txt        # Shared database
├── users.db            # Shared SQLite database
├── .env                # Environment variables (create this)
├── templates/          # HTML templates (shared)
│   └── index.html
└── node_modules/       # Node.js packages (auto-generated)
```

## Deployment

### Local Development
```bash
npm install
npm start
```

### Production (PM2)
```bash
# Install PM2
npm install -g pm2

# Start bot with PM2
pm2 start bot.js --name telegram-bot

# Start control panel with PM2
pm2 start control.js --name control-panel

# Save PM2 configuration
pm2 save

# Auto-start on system boot
pm2 startup
```

### Heroku Deployment
```bash
# Create Procfile
echo "web: node control.js" > Procfile

# Deploy
heroku create
git push heroku main
```

### Docker Deployment
```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install --production
COPY . .
CMD ["node", "bot.js"]
```

## Troubleshooting

### Bot doesn't start
```bash
# Check Node.js version
node --version  # Should be 14+

# Reinstall dependencies
rm -rf node_modules package-lock.json
npm install
```

### Database errors
```bash
# The SQLite database is shared between Python and Node.js versions
# If you encounter errors, delete and let it recreate:
rm users.db
```

### Module not found
```bash
# Install missing module
npm install module-name

# Or reinstall all
npm install
```

## Switching Between Python and Node.js

You can run **either** version - they share the same database!

### To use JavaScript version:
```bash
node bot.js
```

### To use Python version:
```bash
python3 bot.py
```

**Note:** Don't run both simultaneously - they use the same bot token and database.

## Performance Tips

1. **Use PM2** for production (auto-restart, monitoring)
2. **Enable clustering** for high traffic:
   ```bash
   pm2 start bot.js -i max
   ```
3. **Monitor memory**: `pm2 monit`
4. **Check logs**: `pm2 logs telegram-bot`

## Development

### Hot Reload (Development)
```bash
npm run dev
```
Bot automatically restarts when you save changes.

### Debugging
```bash
# Enable debug logs
DEBUG=* node bot.js

# Or use Node.js inspector
node --inspect bot.js
```

## Migration from Python

If you're migrating from Python version:

1. ✅ Database is compatible (no migration needed)
2. ✅ `raw_data.txt` is shared (no changes needed)
3. ✅ `.env` file works the same way
4. ⚠️ Stop Python version before starting JavaScript version
5. ⚠️ Both versions use same bot token (can't run simultaneously)

## Support

- JavaScript version created: 2025-12-08
- Based on Python version functionality
- Both versions maintained separately
- Choose the version you're most comfortable with!

## License

MIT License - Use freely for any purpose.

---

**Made with ❤️ in Node.js**

For Python version documentation, see `README.md` and `DEPLOYMENT.md`.
