# Telegram Bot Control Panel

This project provides a web interface to control your Telegram bot, allowing you to start, stop, restart, and monitor your bot's status and output from a web browser. This solves the problem of your bot stopping when your console closes on platforms like PythonAnywhere.

## Features
- Start/Stop/Restart your bot with simple web buttons
- Real-time status monitoring (Running/Stopped/Error)
- Live output log with timestamps
- Error detection and display
- Works on platforms like PythonAnywhere where console sessions may close

## Setup Instructions

1. Install required dependencies:
```bash
pip install -r requirements.txt
```

2. Make sure your `.env` file contains your bot token:
```
BOT_TOKEN=your_bot_token_here
```

3. Run the control panel:
```bash
python deploy.py
```

4. Access the control panel at `http://localhost:5000`

## Usage
- **Start Bot**: Starts the bot process if it's not already running
- **Stop Bot**: Stops the bot process
- **Restart Bot**: Stops and starts the bot again
- **Status**: Shows current status (Running/Stopped/Error)
- **Output**: Displays the bot's output with timestamps

## Deployment on PythonAnywhere

To deploy on PythonAnywhere:

1. Upload all files to your PythonAnywhere account
2. Create a virtual environment and install dependencies:
```bash
mkvirtualenv --python=/usr/bin/python3.13 myenv
pip3 install -r requirements.txt
```

3. In the Web tab, set your PythonAnywhere Web app to use your `wsgi.py` file
4. Set up your WSGI configuration to point to your Flask app
5. Access the control panel at your PythonAnywhere domain
6. Use the web interface to start/stop your bot as needed

## API Endpoints
- `GET /` - Web interface for bot control
- `GET /status` - Get current bot status and output
- `POST /start` - Start the bot
- `POST /stop` - Stop the bot
- `POST /restart` - Restart the bot

## Troubleshooting

If the bot doesn't start, check:
- Your `.env` file contains the correct `BOT_TOKEN`
- All required dependencies are installed
- The bot.py file has proper permissions

The output log will show any errors that occur during execution.

## Stopping the Server

To stop the server when running locally:
```bash
./stop_server.sh
```