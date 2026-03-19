# bot.py
import re
import json
import logging
import asyncio
import sqlite3
from typing import Dict, Any, Optional
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
import os
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# -------------------
# Config / Dummy data
# -------------------

FIREBASE_URL = "https://numdex-default-rtdb.firebaseio.com/.json"

def get_api_config():
    """Fetch API key and base URL from Firebase."""
    try:
        response = requests.get(FIREBASE_URL, timeout=10)
        response.raise_for_status()
        data = response.json()
        return data.get("api_key"), data.get("base_url")
    except Exception as e:
        logger.error(f"Error fetching API config: {e}")
        return None, None

def search_mobile_api(query: str):
    """Search for mobile number using the external API."""
    api_key, base_url = get_api_config()
    
    if not api_key or not base_url:
        logger.error("Failed to retrieve API configuration.")
        return None

    full_url = f"{base_url}{query}&key={api_key}"
    
    try:
        logger.info(f"Attempting API search for query: {query[:4]}****{query[-3:] if len(query) > 7 else ''}")
        logger.debug(f"API URL (without key): {base_url}{query}")
        
        response = requests.get(full_url, timeout=10)
        logger.debug(f"API Response Status: {response.status_code}")
        
        response.raise_for_status()
        results = response.json()
        
        if "results" in results and results["results"]:
            logger.info(f"API search successful - found {len(results['results'])} result(s)")
            # Return the first result
            return results["results"][0]
        else:
            logger.info("API search returned no results")
            return None

    except requests.exceptions.ConnectionError as e:
        logger.error(f"Connection error - API server unreachable: {e}")
        logger.warning("This may be due to PythonAnywhere's network restrictions on free accounts")
        return None
    except requests.exceptions.Timeout as e:
        logger.error(f"API request timeout: {e}")
        return None
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP error from API: {e} - Status: {response.status_code}")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error during API search: {e}")
        return None
    except ValueError as e:
        logger.error(f"Invalid JSON response from API: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error performing API search: {type(e).__name__}: {e}")
        return None

# Load bot token from .env file
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Load data from raw_data.txt
with open("raw_data.txt", "r") as f:
    raw_data = json.load(f)

MOBILE_DB = {entry["number"]: entry for entry in raw_data["mobile_numbers"]}
AADHAR_DB = {entry["aadhar"]: entry for entry in raw_data["aadhar_numbers"]}
VEHICLE_DB = {entry["vehicle_number"].upper(): entry for entry in raw_data["vehicle_numbers"]}
UPI_DB = {entry["upi_id"]: entry for entry in raw_data["upi_ids"]}

# Combined DB for easy access
ALL_DBS = {
    "mobile": MOBILE_DB,
    "aadhar": AADHAR_DB,
    "vehicle": VEHICLE_DB,
    "upi": UPI_DB
}

# Define button constants
BUTTON_MOBILE = "📱 Mobile Number"
BUTTON_AADHAR = "🪪 Aadhar Number"
BUTTON_VEHICLE = "🚗 Vehicle Number"
BUTTON_UPI = "💳 UPI ID"
BUTTON_CANCEL = "❌ Cancel"
BUTTON_PROFILE = "👤 Profile"
BUTTON_MAIN_MENU = "🏠 Main Menu"
BUTTON_ADD_CREDITS = "💰 Add Credits"
BUTTON_ADMIN_ADD_CREDITS = "💳 Admin: Add Credits"
BUTTON_ADMIN_USERS = "👥 Admin: User List"

# Credit system constants
INITIAL_CREDITS = 10
CREDIT_PER_SEARCH = 1

# Admin user ID (replace with actual admin user ID)
ADMIN_USER_IDS = [1979065053, 8437274868]  # Add your admin user IDs here

# SQLite database setup
def init_db():
    """Initialize the SQLite database and create the users table if it doesn't exist."""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''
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
    ''')
    conn.commit()
    conn.close()

def get_user_profile(user_id: int, first_name: str = "User"):
    """Get user profile from database or create a new one if it doesn't exist."""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()

    # Check if user exists in the database
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()

    if row:
        # User exists, return profile from database
        user_id, first_name, credits, searches_used, searches_today, last_search_date, created_at, last_activity = row
        conn.close()
        return UserProfile(user_id, first_name, credits, searches_used, searches_today, last_search_date, created_at, last_activity)
    else:
        # User doesn't exist, create a new one
        conn.close()
        profile = UserProfile(user_id, first_name)
        profile.save_to_db()
        return profile

def update_user_credits(user_id: int, credits: int):
    """Update user credits in the database."""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()

    cursor.execute('''
        UPDATE users
        SET credits = ?, last_activity = ?
        WHERE user_id = ?
    ''', (credits, datetime.now().isoformat(), user_id))

    conn.commit()
    conn.close()

def add_user_search(user_id: int):
    """Increment user search counters in the database."""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()

    today = datetime.now().strftime("%Y-%m-%d")

    # Update searches_today and searches_used, and reset date if needed
    cursor.execute('''
        UPDATE users
        SET searches_used = searches_used + 1,
            searches_today = CASE
                WHEN last_search_date = ? THEN searches_today + 1
                ELSE 1
            END,
            last_search_date = ?,
            last_activity = ?
        WHERE user_id = ?
    ''', (today, today, datetime.now().isoformat(), user_id))

    conn.commit()
    conn.close()

def update_user_activity(user_id: int):
    """Update user's last activity timestamp."""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()

    cursor.execute('''
        UPDATE users
        SET last_activity = ?
        WHERE user_id = ?
    ''', (datetime.now().isoformat(), user_id))

    conn.commit()
    conn.close()

def get_all_users():
    """Get all users from the database."""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()

    cursor.execute('SELECT user_id, first_name, credits FROM users ORDER BY last_activity DESC')
    rows = cursor.fetchall()

    conn.close()
    return rows

# Initialize database on startup
init_db()

# -------------------
# Logging
# -------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# -------------------
# Profile and credit system
# -------------------
class UserProfile:
    def __init__(self, user_id: int, first_name: str = "User", credits: int = INITIAL_CREDITS,
                 searches_used: int = 0, searches_today: int = 0, last_search_date: str = None,
                 created_at: str = None, last_activity: str = None):
        self.user_id = user_id
        self.first_name = first_name
        self.credits = credits
        self.searches_used = searches_used
        self.searches_today = searches_today
        self.last_search_date = last_search_date or datetime.now().strftime("%Y-%m-%d")
        self.created_at = created_at or datetime.now().isoformat()
        self.last_activity = last_activity or datetime.now().isoformat()

    def add_credits(self, amount: int):
        self.credits += amount
        self.last_activity = datetime.now().isoformat()
        update_user_credits(self.user_id, self.credits)

    def use_credit(self):
        if self.credits > 0:
            self.credits -= CREDIT_PER_SEARCH
            self.searches_used += 1
            self.searches_today += 1
            self.last_activity = datetime.now().isoformat()
            add_user_search(self.user_id)
            update_user_credits(self.user_id, self.credits)
            return True
        return False

    # Daily search reset functionality has been removed
    # Credit system now works independently without daily limits

    def save_to_db(self):
        """Save the user profile to the database."""
        conn = sqlite3.connect('users.db')
        cursor = conn.cursor()

        # Check if user exists
        cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (self.user_id,))
        existing = cursor.fetchone()

        if existing:
            # Update existing user
            cursor.execute('''
                UPDATE users
                SET first_name = ?, credits = ?, searches_used = ?, searches_today = ?,
                    last_search_date = ?, created_at = ?, last_activity = ?
                WHERE user_id = ?
            ''', (self.first_name, self.credits, self.searches_used, self.searches_today,
                  self.last_search_date, self.created_at, self.last_activity, self.user_id))
        else:
            # Insert new user
            cursor.execute('''
                INSERT INTO users (user_id, first_name, credits, searches_used, searches_today,
                                   last_search_date, created_at, last_activity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (self.user_id, self.first_name, self.credits, self.searches_used, self.searches_today,
                  self.last_search_date, self.created_at, self.last_activity))

        conn.commit()
        conn.close()

# -------------------
# Validation helpers
# -------------------
def normalize_phone_number(text: str) -> str:
    """Strip everything except digits for phone numbers."""
    digits = re.sub(r"\D", "", text)
    return digits

def normalize_vehicle_number(text: str) -> str:
    """Normalize vehicle number by removing spaces and special characters, and converting to uppercase."""
    return re.sub(r'[^A-Za-z0-9]', '', text).upper()

def is_plausible_mobile(digits: str) -> bool:
    """Validate Indian mobile numbers (10 digits, starting with 6-9)."""
    if not digits.isdigit():
        return False
    if len(digits) == 10:
        return digits[0] in "6789"
    elif len(digits) == 12 and digits.startswith("91"):
        return digits[2] in "6789"
    return False

def is_plausible_aadhar(text: str) -> bool:
    """Validate Aadhar number (12 digits)."""
    if not text.isdigit():
        return False
    return len(text) == 12

def is_plausible_vehicle(text: str) -> bool:
    """Basic vehicle number validation - Indian format."""
    # Basic pattern: 2 letters, 1-2 digits, 1-2 letters, 1-4 digits
    pattern = r'^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{1,4}$'
    return bool(re.match(pattern, text))

def is_plausible_upi(text: str) -> bool:
    """Basic UPI ID validation."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+$'
    return bool(re.match(pattern, text))

def identify_input_type(text: str) -> Optional[str]:
    """Identify the type of input based on pattern matching."""
    clean_text = text.strip()

    # Check if it's a phone number (normalize first)
    digits_only = normalize_phone_number(clean_text)
    if is_plausible_mobile(digits_only):
        return "mobile"

    # Check if it's an Aadhar number
    if is_plausible_aadhar(clean_text):
        return "aadhar"

    # Check if it's a vehicle number (normalize first)
    normalized_vehicle = normalize_vehicle_number(clean_text)
    if is_plausible_vehicle(normalized_vehicle):
        return "vehicle"

    # Check if it's a UPI ID
    if is_plausible_upi(clean_text):
        return "upi"

    return None

def format_record(input_type: str, input_value: str, rec: Dict[str, Any]) -> str:
    """Format the result based on input type."""
    lines = [f"🔍 Result for: {input_value}"]

    # Format based on type
    if input_type == "mobile":
        lines.append(f"📱 Name: {rec.get('name', 'N/A')}")
        lines.append(f"👨 Father Name: {rec.get('father_name', 'N/A')}")
        lines.append(f"📧 Email: {rec.get('email', 'N/A')}")
        lines.append(f"🏠 Address: {rec.get('address', 'N/A')}")
        lines.append(f"⭕ Circle: {rec.get('circle', 'N/A')}")
        lines.append(f"📞 Alt Mobile: {rec.get('alternate_mobile', 'N/A')}")
        lines.append(f"🪪 Aadhar: {rec.get('aadhar', 'N/A')}")
        # Keep old fields if they exist, just in case
        if 'carrier' in rec: lines.append(f"📶 Carrier: {rec['carrier']}")
        if 'registration_date' in rec: lines.append(f"📅 Registration Date: {rec['registration_date']}")
        if 'status' in rec: lines.append(f">Status: {rec['status']}")
    elif input_type == "aadhar":
        lines.append(f"👤 Name: {rec.get('name', 'N/A')}")
        lines.append(f"🎂 DOB: {rec.get('dob', 'N/A')}")
        lines.append(f"🚻 Gender: {rec.get('gender', 'N/A')}")
        lines.append(f"🏠 Address: {rec.get('address', 'N/A')}")
        lines.append(f"📅 Enrollment Date: {rec.get('enrollment_date', 'N/A')}")
        lines.append(f">Status: {rec.get('status', 'N/A')}")
    elif input_type == "vehicle":
        lines.append(f"👤 Owner: {rec.get('owner_name', 'N/A')}")
        lines.append(f"🚗 Model: {rec.get('model', 'N/A')}")
        lines.append(f"🏭 Manufacturer: {rec.get('manufacturer', 'N/A')}")
        lines.append(f"📅 Year: {rec.get('year', 'N/A')}")
        lines.append(f"⛽ Fuel Type: {rec.get('fuel_type', 'N/A')}")
        lines.append(f"🎨 Color: {rec.get('color', 'N/A')}")
        lines.append(f"🛡️ Insurance Validity: {rec.get('insurance_validity', 'N/A')}")
    elif input_type == "upi":
        lines.append(f"👤 Name: {rec.get('name', 'N/A')}")
        lines.append(f"🏦 Bank: {rec.get('bank', 'N/A')}")
        lines.append(f">Type: {rec.get('account_type', 'N/A')}")
        lines.append(f"📅 Last Transaction: {rec.get('last_transaction_date', 'N/A')}")
        lines.append(f">Status: {rec.get('status', 'N/A')}")

    return "\n".join(lines)

def get_main_keyboard(user_id: int):
    """Return the main keyboard based on user type (admin or regular)."""
    if user_id in ADMIN_USER_IDS:
        # Admin keyboard
        keyboard = [
            [KeyboardButton(BUTTON_MOBILE), KeyboardButton(BUTTON_AADHAR)],
            [KeyboardButton(BUTTON_VEHICLE), KeyboardButton(BUTTON_UPI)],
            [KeyboardButton(BUTTON_PROFILE)],
            [KeyboardButton(BUTTON_ADMIN_ADD_CREDITS), KeyboardButton(BUTTON_ADMIN_USERS)]
        ]
    else:
        # Regular user keyboard
        keyboard = [
            [KeyboardButton(BUTTON_MOBILE), KeyboardButton(BUTTON_AADHAR)],
            [KeyboardButton(BUTTON_VEHICLE), KeyboardButton(BUTTON_UPI)],
            [KeyboardButton(BUTTON_PROFILE)]
        ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_search_keyboard():
    """Return the search options keyboard."""
    keyboard = [
        [KeyboardButton(BUTTON_MOBILE)],
        [KeyboardButton(BUTTON_AADHAR)],
        [KeyboardButton(BUTTON_VEHICLE)],
        [KeyboardButton(BUTTON_UPI)],
        [KeyboardButton(BUTTON_MAIN_MENU)]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_cancel_keyboard():
    """Return a keyboard with a cancel button."""
    keyboard = [
        [KeyboardButton(BUTTON_CANCEL)]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_profile_text(user_profile: UserProfile) -> str:
    """Generate profile information text."""
    from datetime import datetime
    # Convert string dates to datetime objects if they are strings
    if isinstance(user_profile.created_at, str):
        created_dt = datetime.fromisoformat(user_profile.created_at.replace('Z', '+00:00'))
        created_formatted = created_dt.strftime('%Y-%m-%d %H:%M')
    else:
        created_formatted = user_profile.created_at.strftime('%Y-%m-%d %H:%M')

    if isinstance(user_profile.last_activity, str):
        last_activity_dt = datetime.fromisoformat(user_profile.last_activity.replace('Z', '+00:00'))
        last_activity_formatted = last_activity_dt.strftime('%Y-%m-%d %H:%M')
    else:
        last_activity_formatted = user_profile.last_activity.strftime('%Y-%m-%d %H:%M')

    return (
        f"👤 <b>Profile Information</b>\n"
        f"Name: {user_profile.first_name}\n"
        f"User ID: {user_profile.user_id}\n\n"
        f"💰 <b>Credit Information</b>\n"
        f"Current Credits: <b>{user_profile.credits}</b>\n"
        f"Searches Used: {user_profile.searches_used}\n"
        f"Searches Today: {user_profile.searches_today}\n\n"
        f"📅 <b>Account Details</b>\n"
        f"Account Created: {created_formatted}\n"
        f"Last Activity: {last_activity_formatted}"
    )

# -------------------
# Bot handlers
# -------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    first_name = update.effective_user.first_name or "User"

    # Initialize user profile if not exists
    if 'user_profiles' not in context.bot_data:
        context.bot_data['user_profiles'] = {}

    if user_id not in context.bot_data['user_profiles']:
        context.bot_data['user_profiles'][user_id] = get_user_profile(user_id, first_name)
        logger.info(f"New user registered: {first_name} (ID: {user_id})")

    user_profile = context.bot_data['user_profiles'][user_id]

    welcome_text = (
        f"🤖 Welcome to the Sahayogi Bot, {first_name}!\n\n"
        f"💰 You have <b>{user_profile.credits}</b> credits available.\n\n"
        f"Select the type of search you'd like to perform:"
    )
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard(user_id), parse_mode='HTML')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user_id = update.effective_user.id
    first_name = update.effective_user.first_name or "User"

    # Initialize user profile if not exists
    if 'user_profiles' not in context.bot_data:
        context.bot_data['user_profiles'] = {}

    if user_id not in context.bot_data['user_profiles']:
        context.bot_data['user_profiles'][user_id] = get_user_profile(user_id, first_name)

    user_profile = context.bot_data['user_profiles'][user_id]

    # Handle main menu button
    if text == BUTTON_MAIN_MENU:
        welcome_text = (
            f"🤖 Welcome back, {first_name}!\n\n"
            f"💰 You have <b>{user_profile.credits}</b> credits available.\n\n"
            f"Select the type of search you'd like to perform:"
        )
        await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard(user_id), parse_mode='HTML')
        return

    # Handle profile button
    if text == BUTTON_PROFILE:
        profile_text = get_profile_text(user_profile)
        await update.message.reply_text(profile_text, reply_markup=get_main_keyboard(user_id), parse_mode='HTML')
        return

    # Handle add credits button (for regular users shows message, for admins shows admin command)
    if text == BUTTON_ADD_CREDITS:
        if user_id in ADMIN_USER_IDS:
            # Admin functionality
            await update.message.reply_text(
                "💳 Admin: Use /addcredits USER_ID AMOUNT to add credits to users.",
                reply_markup=get_main_keyboard(user_id)
            )
        else:
            # Regular user - inform them credits can only be added by admin
            await update.message.reply_text(
                "❌ Credit top-up is only available for administrators. Contact admin to add more credits.",
                reply_markup=get_main_keyboard(user_id)
            )
        return

    # Handle admin-specific buttons
    if text == BUTTON_ADMIN_ADD_CREDITS:
        if user_id not in ADMIN_USER_IDS:
            await update.message.reply_text("❌ Access denied. Admin privileges required.")
            return

        await update.message.reply_text(
            "💳 Admin: Use /addcredits USER_ID AMOUNT to add credits to users.",
            reply_markup=get_main_keyboard(user_id)
        )
        return

    if text == BUTTON_ADMIN_USERS:
        if user_id not in ADMIN_USER_IDS:
            await update.message.reply_text("❌ Access denied. Admin privileges required.")
            return

        # List all users
        users_text = "👥 User List:\n\n"
        for uid, profile in context.bot_data['user_profiles'].items():
            users_text += f"• {profile.first_name} (ID: {uid}) - Credits: {profile.credits}\n"

        await update.message.reply_text(users_text, reply_markup=get_main_keyboard(user_id))
        return

    # Handle the cancel button
    if text == BUTTON_CANCEL:
        await update.message.reply_text(
            f"Operation cancelled. You have <b>{user_profile.credits}</b> credits remaining.",
            reply_markup=get_main_keyboard(user_id),
            parse_mode='HTML'
        )
        return

    # Check if user clicked on one of the input type buttons
    if text in [BUTTON_MOBILE, BUTTON_AADHAR, BUTTON_VEHICLE, BUTTON_UPI]:
        # Check if user has enough credits
        if user_profile.credits <= 0:
            await update.message.reply_text(
                "❌ Insufficient credits! Contact admin for additional credits.",
                reply_markup=get_main_keyboard(user_id)
            )
            return

        # Set the expected input type in user data
        if text == BUTTON_MOBILE:
            context.user_data['expected_input_type'] = 'mobile'
            await update.message.reply_text("📱 Please enter a mobile number (10 digits):", reply_markup=get_cancel_keyboard())
        elif text == BUTTON_AADHAR:
            context.user_data['expected_input_type'] = 'aadhar'
            await update.message.reply_text("🪪 Please enter an Aadhar number (12 digits):", reply_markup=get_cancel_keyboard())
        elif text == BUTTON_VEHICLE:
            context.user_data['expected_input_type'] = 'vehicle'
            await update.message.reply_text("🚗 Please enter a vehicle number (e.g., MH04AB1234):", reply_markup=get_cancel_keyboard())
        elif text == BUTTON_UPI:
            context.user_data['expected_input_type'] = 'upi'
            await update.message.reply_text("💳 Please enter a UPI ID (e.g., user@bank):", reply_markup=get_cancel_keyboard())
        return

    # If user is in an input flow, process the input
    if 'expected_input_type' in context.user_data:
        expected_type = context.user_data['expected_input_type']

        # Validate input based on expected type
        if expected_type == 'mobile' and not is_plausible_mobile(normalize_phone_number(text)):
            await update.message.reply_text(f"❌ Invalid mobile number. Please enter a 10-digit Indian mobile number starting with 6-9.", reply_markup=get_cancel_keyboard())
            return
        elif expected_type == 'aadhar' and not is_plausible_aadhar(text):
            await update.message.reply_text(f"❌ Invalid Aadhar number. Please enter a 12-digit number.", reply_markup=get_cancel_keyboard())
            return
        elif expected_type == 'vehicle' and not is_plausible_vehicle(normalize_vehicle_number(text)):
            await update.message.reply_text(f"❌ Invalid vehicle number. Please enter in format like MH04AB1234.", reply_markup=get_cancel_keyboard())
            return
        elif expected_type == 'upi' and not is_plausible_upi(text):
            await update.message.reply_text(f"❌ Invalid UPI ID. Please enter in format like user@bank.", reply_markup=get_cancel_keyboard())
            return

        # Check if user has enough credits BEFORE searching
        if user_profile.credits <= 0:
            await update.message.reply_text(
                "❌ Insufficient credits! Contact admin for additional credits.",
                reply_markup=get_main_keyboard(user_id)
            )
            return

        # If input is valid, perform the search
        if expected_type == 'mobile':
            lookup_key = normalize_phone_number(text)
            # Use API for mobile search
            # Run in executor to avoid blocking the event loop
            loop = asyncio.get_running_loop()
            record = await loop.run_in_executor(None, search_mobile_api, lookup_key)
            
            # Fallback to local DB if API returns nothing (optional, but good for reliability)
            if not record:
                record = MOBILE_DB.get(lookup_key)
            
            # We already have the record, so set db to None to skip the generic db.get call below
            db = None 
            
        elif expected_type == 'aadhar':
            lookup_key = text  # Aadhar doesn't need normalization beyond removing spaces
            db = AADHAR_DB
        elif expected_type == 'vehicle':
            lookup_key = normalize_vehicle_number(text)
            db = VEHICLE_DB
        elif expected_type == 'upi':
            lookup_key = text.lower()  # Case-insensitive lookup for UPI
            db = UPI_DB
        else:
            await update.message.reply_text("❌ Unsupported input type.")
            return

        # Clear the expected input type
        del context.user_data['expected_input_type']

        if db is not None:
            record = db.get(lookup_key)
            
        # Only deduct credits if data is found
        if record:
            # Deduct credit now that we have valid results
            if not user_profile.use_credit():
                await update.message.reply_text(
                    "❌ Insufficient credits! Contact admin for additional credits.",
                    reply_markup=get_main_keyboard(user_id)
                )
                return
            
            response = format_record(expected_type, text, record)
            await update.message.reply_text(
                f"{response}\n\n💰 Credits remaining: <b>{user_profile.credits}</b>",
                reply_markup=get_main_keyboard(user_id),
                parse_mode='HTML'
            )
        else:
            # No data found - don't charge credits
            await update.message.reply_text(
                f"🔍 No information found for {text}.\n\n💰 Credits NOT deducted. You still have <b>{user_profile.credits}</b> credits.",
                reply_markup=get_main_keyboard(user_id),
                parse_mode='HTML'
            )
        return

    # If not in input flow and text doesn't match button names, try automatic detection
    input_type = identify_input_type(text)

    if not input_type:
        await update.message.reply_text(
            f"❌ Unable to identify input type. You have <b>{user_profile.credits}</b> credits remaining.\n\n"
            f"Please select a search type from the buttons below:",
            reply_markup=get_main_keyboard(user_id),
            parse_mode='HTML'
        )
        return

    # Check if user has enough credits for automatic detection
    if user_profile.credits <= 0:
        await update.message.reply_text(
            "❌ Insufficient credits! Contact admin for additional credits.",
            reply_markup=get_main_keyboard(user_id)
        )
        return

    # Normalize input based on type for lookup
    if input_type == "mobile":
        lookup_key = normalize_phone_number(text)
        # Use API for mobile search
        loop = asyncio.get_running_loop()
        record = await loop.run_in_executor(None, search_mobile_api, lookup_key)
        if not record:
            record = MOBILE_DB.get(lookup_key)
        db = None
    elif input_type == "aadhar":
        lookup_key = text  # Aadhar doesn't need normalization beyond removing spaces
        db = AADHAR_DB
    elif input_type == "vehicle":
        lookup_key = normalize_vehicle_number(text)
        db = VEHICLE_DB
    elif input_type == "upi":
        lookup_key = text.lower()  # Case-insensitive lookup for UPI
        db = UPI_DB
    else:
        await update.message.reply_text("❌ Unsupported input type.", reply_markup=get_main_keyboard(user_id))
        return

    if db is not None:
        record = db.get(lookup_key)
        
    # Only deduct credits if data is found
    if record:
        # Deduct credit now that we have valid results
        if not user_profile.use_credit():
            await update.message.reply_text(
                "❌ Insufficient credits! Contact admin for additional credits.",
                reply_markup=get_main_keyboard(user_id)
            )
            return
        
        response = format_record(input_type, text, record)
        await update.message.reply_text(
            f"{response}\n\n💰 Credits remaining: <b>{user_profile.credits}</b>",
            reply_markup=get_main_keyboard(user_id),
            parse_mode='HTML'
        )
    else:
        # No data found - don't charge credits
        await update.message.reply_text(
            f"🔍 No information found for {text}.\n\n💰 Credits NOT deducted. You still have <b>{user_profile.credits}</b> credits.",
            reply_markup=get_main_keyboard(user_id),
            parse_mode='HTML'
        )

# Admin-only command to add credits to a user
# Usage: /addcredits USER_ID AMOUNT
async def add_credits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    # Check if user is admin
    if user_id not in ADMIN_USER_IDS:
        await update.message.reply_text("❌ Access denied. Admin privileges required.")
        return

    args = context.args
    if len(args) != 2:
        await update.message.reply_text(
            "📝 <b>Add Credits Command</b>\n\n"
            "<b>Usage:</b> /addcredits USER_ID AMOUNT\n\n"
            "<b>Example:</b> /addcredits 123456789 50\n"
            "This will add 50 credits to user 123456789",
            parse_mode='HTML'
        )
        return

    try:
        target_user_id = int(args[0])
        amount = int(args[1])
    except ValueError:
        await update.message.reply_text(
            "❌ <b>Invalid input!</b>\n\n"
            "Both USER_ID and AMOUNT must be valid numbers.\n\n"
            "<b>Example:</b> /addcredits 123456789 50",
            parse_mode='HTML'
        )
        return
    
    # Validate amount
    if amount <= 0:
        await update.message.reply_text("❌ Amount must be a positive number.")
        return
    
    if amount > 10000:
        await update.message.reply_text("⚠️ Amount seems very high. Maximum allowed is 10000 credits per transaction.")
        return

    # Initialize bot_data if needed
    if 'user_profiles' not in context.bot_data:
        context.bot_data['user_profiles'] = {}

    # Check if target user exists in profiles
    if target_user_id not in context.bot_data['user_profiles']:
        await update.message.reply_text(
            f"❌ <b>User not found!</b>\n\n"
            f"User ID {target_user_id} has not started the bot yet.\n"
            f"They need to send /start first before you can add credits.",
            parse_mode='HTML'
        )
        return

    # Add credits to the target user
    target_profile = context.bot_data['user_profiles'][target_user_id]
    old_balance = target_profile.credits
    target_profile.add_credits(amount)
    new_balance = target_profile.credits

    await update.message.reply_text(
        f"✅ <b>Credits Added Successfully!</b>\n\n"
        f"👤 User: {target_profile.first_name}\n"
        f"🆔 User ID: {target_user_id}\n"
        f"➕ Credits Added: <b>+{amount}</b>\n"
        f"💰 Old Balance: {old_balance}\n"
        f"💰 New Balance: <b>{new_balance}</b>",
        parse_mode='HTML'
    )

# Optional admin-only command to add dummy entries during runtime
# WARNING: in real bot, protect this with admin checks.
async def add_dummy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    # Check if user is admin
    if user_id not in ADMIN_USER_IDS:
        await update.message.reply_text("❌ Access denied. Admin privileges required.")
        return

    # usage: /add mobile 9876543210 name="Jane" address="Home"
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /add <type> <id> key1=value1 key2=value2 ...\nTypes: mobile, aadhar, vehicle, upi")
        return

    input_type = args[0].lower()
    if input_type not in ALL_DBS:
        await update.message.reply_text("Invalid type. Valid types: mobile, aadhar, vehicle, upi")
        return

    identifier = args[1]
    db = ALL_DBS[input_type]

    # parse key=val pairs
    kv = {}
    for token in args[2:]:
        if "=" in token:
            k, v = token.split("=", 1)
            kv[k.strip()] = v.strip().strip('"').strip("'")
    if not kv:
        await update.message.reply_text("No key=value pairs provided.")
        return

    db[identifier] = kv
    await update.message.reply_text(f"Added {input_type} record for {identifier}.")

# -------------------
# Main
# -------------------
import asyncio
from telegram import Bot, Update

class SimpleContext:
    """Minimal context object to provide a .bot and .args like ContextTypes.DEFAULT_TYPE."""
    def __init__(self, bot: Bot, args=None):
        self.bot = bot
        self.args = args or []
        self.user_data = {}
        self.bot_data = {}

async def async_polling_loop(token: str):
    """
    Async long-polling loop using Bot.get_updates (awaited).
    Calls your async handlers (start, handle_message, add_dummy) directly.
    """
    from telegram.request import HTTPXRequest

    # Create request object with timeout parameters
    request = HTTPXRequest(
        connect_timeout=10.0,  # Connection timeout
        read_timeout=30.0,     # Read timeout
        write_timeout=10.0,    # Write timeout
        pool_timeout=30.0      # Pool timeout
    )

    bot = Bot(token=token, request=request)
    offset = None
    user_data_store = {}  # Simple in-memory storage for user data
    bot_data = {'user_profiles': {}}  # Store user profiles

    logger.info("Starting async polling loop (fallback). Press Ctrl+C to stop.")
    try:
        while True:
            try:
                # await get_updates (timeout is server-side long-poll duration)
                updates = await bot.get_updates(offset=offset, timeout=30)
                for upd in updates:
                    offset = upd.update_id + 1

                    # Create a temporary context with user data
                    user_id = upd.effective_user.id if upd.effective_user else None
                    if user_id not in user_data_store:
                        user_data_store[user_id] = {}

                    # if it's not a message or not text, skip for now
                    if not getattr(upd, "message", None) or not getattr(upd.message, "text", None):
                        continue

                    text = upd.message.text.strip()
                    if text.startswith("/"):
                        parts = text.split()
                        cmd = parts[0].lstrip("/").lower()
                        args = parts[1:]
                        ctx = SimpleContext(bot=bot, args=args)
                        ctx.user_data = user_data_store[user_id]  # Add user data to context
                        ctx.bot_data = bot_data  # Add bot data to context

                        if cmd == "start":
                            await start(upd, ctx)
                        elif cmd == "add":
                            ctx.args = args
                            await add_dummy(upd, ctx)
                        elif cmd == "addcredits":
                            ctx.args = args
                            await add_credits(upd, ctx)
                        else:
                            await upd.message.reply_text(f"Unknown command: {cmd}")
                    else:
                        ctx = SimpleContext(bot=bot, args=[])
                        ctx.user_data = user_data_store[user_id]  # Add user data to context
                        ctx.bot_data = bot_data  # Add bot data to context
                        await handle_message(upd, ctx)

            except Exception as e:
                # Handle timeout and network errors specifically
                if hasattr(e, '__cause__') and isinstance(e.__cause__, asyncio.TimeoutError):
                    logger.warning("Request timed out, retrying in 5 seconds...")
                    await asyncio.sleep(5)
                elif "timed out" in str(e).lower() or "timeout" in str(e).lower():
                    logger.warning(f"Timeout error occurred: {e}, retrying in 5 seconds...")
                    await asyncio.sleep(5)
                else:
                    logger.error(f"Unexpected error in polling loop: {e}")
                    logger.exception(e)
                    # Wait a bit before retrying to avoid spamming
                    await asyncio.sleep(5)
                    continue

            # small idle sleep to be polite (not strictly necessary because get_updates long-polls)
            await asyncio.sleep(0.1)

    except asyncio.CancelledError:
        logger.info("Polling loop cancelled.")
    except KeyboardInterrupt:
        logger.info("Polling stopped by user (KeyboardInterrupt).")
    except Exception:
        logger.exception("Polling loop crashed.")
        raise
    finally:
        # attempt a graceful shutdown of the bot client
        try:
            await bot.session.close()
        except Exception:
            pass

def main():
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN":
        logger.error("BOT_TOKEN missing or set to placeholder. Set BOT_TOKEN in environment.")
        print("Error: BOT_TOKEN missing. Export BOT_TOKEN environment variable or set it in your config.")
        return

    # Run the async polling loop
    try:
        asyncio.run(async_polling_loop(BOT_TOKEN))
    except KeyboardInterrupt:
        logger.info("Bot stopped (KeyboardInterrupt).")

if __name__ == "__main__":
    main()