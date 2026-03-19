# Deployment Instructions for PythonAnywhere

This guide will help you deploy your Telegram OSINT bot on PythonAnywhere.

## Prerequisites

1. A Telegram Bot Token (get it from [@BotFather](https://t.me/BotFather))
2. A PythonAnywhere account (free tier is sufficient)

## Step-by-Step Deployment

### 1. Prepare Your Files

Upload the following files to your PythonAnywhere account:
- `bot.py` - Main bot application
- `requirements.txt` - Dependencies list  
- `raw_data.txt` - Data file with sample records
- `.env` - Environment variables file (optional, see step 4)

### 2. Install Dependencies

In the PythonAnywhere Bash console, run:

```bash
pip3 install -r requirements.txt
```

### 3. Set Up Environment Variable

Go to your PythonAnywhere dashboard:
1. Click on "Account" tab
2. Scroll down to "Environment Variables" section
3. Add: 
   - Key: `BOT_TOKEN`
   - Value: Your actual bot token from BotFather

### 4. Run the Bot

The bot uses long polling, so you can run it directly:

```bash
python3 bot.py
```

### 5. Keep the Bot Running (For Free Accounts)

Since free PythonAnywhere accounts don't allow persistent processes, you have a few options:

#### Option A: Use a Task Scheduler
1. Go to the "Tasks" tab in PythonAnywhere
2. Add a recurring task to run your bot periodically (e.g., daily)
3. Command: `python3 /home/yourusername/mysite/bot.py`

#### Option B: Use Screen/Tmux (Paid accounts only)
```bash
screen -S bot_session
python3 bot.py
# Detach with Ctrl+A, then D
```

### 6. Alternative: Webhook Implementation

For a more reliable production setup, consider implementing webhooks instead of polling:

1. Set up a webhook-enabled version of the bot
2. Use PythonAnywhere's web application feature
3. Configure the webhook URL to point to your PythonAnywhere domain

## Important Notes

- The bot stores user data in `users.db` (SQLite database), which will persist between runs
- Free accounts may have connection timeouts, so polling frequency may need adjustment
- Store sensitive information like bot tokens securely
- Monitor logs regularly to ensure the bot is functioning correctly

## Troubleshooting

- If the bot crashes, check the error logs in the PythonAnywhere console
- Make sure all dependencies are installed (`pip3 install -r requirements.txt`)
- Verify that the BOT_TOKEN environment variable is set correctly
- Check that the `users.db` database file has proper write permissions