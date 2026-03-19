# Admin Guide - Telegram OSINT Bot

## Admin User IDs

The following users have admin privileges:
- **1979065053** (Primary Admin)
- **8437274868** (Secondary Admin)

## Admin Features

### 1. Add Credits to Users

**Command:** `/addcredits USER_ID AMOUNT`

**Description:** Add credits to any user's account. Only admins can use this command.

**Usage Examples:**
```
/addcredits 123456789 50
```
This adds 50 credits to user ID 123456789.

**Validation:**
- ✅ Only admins can run this command
- ✅ Amount must be a positive number
- ✅ Amount cannot exceed 10,000 per transaction
- ✅ Target user must have started the bot (sent /start)

**Success Response:**
```
✅ Credits Added Successfully!

👤 User: John Doe
🆔 User ID: 123456789
➕ Credits Added: +50
💰 Old Balance: 25
💰 New Balance: 75
```

**Error Messages:**

1. **User not found:**
```
❌ User not found!

User ID 123456789 has not started the bot yet.
They need to send /start first before you can add credits.
```

2. **Invalid input:**
```
❌ Invalid input!

Both USER_ID and AMOUNT must be valid numbers.

Example: /addcredits 123456789 50
```

3. **Access denied (non-admin):**
```
❌ Access denied. Admin privileges required.
```

### 2. View All Users

**Access via Web Interface:**
Click the **"👥 Admin: User List"** button in the bot menu.

**Shows:**
- User name
- User ID
- Current credits

### 3. Admin Menu Buttons

Admins have additional buttons in their keyboard:
- **💳 Admin: Add Credits** - Shows how to use /addcredits command
- **👥 Admin: User List** - Displays all registered users

## How to Get a User ID

To add credits to a user, you need their User ID. Users can find their own ID by:
1. Opening their profile in the bot (click **👤 Profile**)
2. Their User ID is displayed in the profile information

## Best Practices

1. **Verify User ID** - Double-check the user ID before adding credits
2. **Reasonable Amounts** - Add credits in reasonable amounts (max 10,000 per transaction)
3. **Monitor Usage** - Check user list regularly to see credit usage patterns
4. **Communication** - Inform users when you add credits to their account

## Technical Details

- Credits are stored in SQLite database (`users.db`)
- Changes are persistent across bot restarts
- All credit additions are logged in the system
- Admin IDs are defined in `bot.py` line 96

## Adding More Admins

To add more admin users, edit `bot.py`:

```python
# Line 96 in bot.py
ADMIN_USER_IDS = [1979065053, 8437274868, NEW_USER_ID]
```

Replace `NEW_USER_ID` with the actual user ID, then restart the bot.
