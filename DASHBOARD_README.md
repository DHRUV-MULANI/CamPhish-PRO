# 🌐 Web Dashboard - OSINT Search Interface

## Overview

The **Web Dashboard** provides a beautiful, user-friendly interface for performing OSINT searches directly from your browser - no Telegram required!

## Features

✨ **Modern UI** - Beautiful gradient design with smooth animations  
🔍 **Multi-Type Search** - Search mobile, Aadhar, vehicle, and UPI  
📊 **Multiple Results** - Displays ALL results when API returns multiple matches  
📈 **Real-Time Stats** - View total searches, results found, and active users  
⚡ **Fast** - Instant search with API integration and local fallback  
📱 **Responsive** - Works perfectly on desktop, tablet, and mobile  

## Quick Start

### 1. Install Dependencies (if not already done)
```bash
npm install
```

### 2. Run the Dashboard
```bash
npm run dashboard
```

### 3. Open in Browser
```
http://localhost:3000
```

## Dashboard Features

### Search Types

**📱 Mobile Number**
- Enter 10-digit Indian mobile number
- API search with multiple results support
- Fallback to local database
- Shows: Name, Father Name, Email, Address, Circle, Alt Mobile, Aadhar

**🪪 Aadhar Number**  
- Enter 12-digit Aadhar number
- Shows: Name, DOB, Gender, Address, Enrollment Date

**🚗 Vehicle Number**
- Enter vehicle registration (e.g., MH04AB1234)
- Shows: Owner, Model, Manufacturer, Year, Fuel Type, Color

**💳 UPI ID**
- Enter UPI ID (e.g., user@bank)
- Shows: Name, Bank, Account Type, Last Transaction

### Multiple Results Display

When the API returns multiple results (e.g., 2 records):
```
📊 Result 1 of 2
[First record details]

📊 Result 2 of 2
[Second record details]
```

Each result is displayed in a separate card with all information clearly organized.

### Statistics Dashboard

Real-time statistics shown at the bottom:
- **Total Searches** - Number of searches performed in this session
- **Results Found** - Total number of results discovered
- **Active Users** - Number of users in the database

## API vs Dashboard

| Feature | Telegram Bot | Web Dashboard |
|---------|-------------|---------------|
| Access | Requires Telegram app | Web browser only |
| Credits | Yes (tracking per user) | No (unlimited searches) |
| Authentication | Telegram user ID | None (open access) |
| Multiple Results | Shows all sequentially | Shows all simultaneously |
| Mobile Friendly | Native Telegram | Responsive web design |
| Best For | End users | Admins/internal team |

## Configuration

### Change Port

Default port is `3000`. To change it:

```bash
# Set environment variable
export DASHBOARD_PORT=8080
npm run dashboard

# Or edit dashboard.js line 11
const PORT = process.env.DASHBOARD_PORT || 3000;
```

### Secure the Dashboard

For production, add authentication:

```javascript
// Add before routes in dashboard.js
const basicAuth = require('express-basic-auth');

app.use(basicAuth({
    users: { 'admin': 'your_password_here' },
    challenge: true
}));
```

Install dependency:
```bash
npm install express-basic-auth
```

## Screenshots

### Search Interface
```
╔══════════════════════════════════════╗
║     🔍 OSINT Search Dashboard        ║
║  Advanced Information Retrieval      ║
╠══════════════════════════════════════╣
║  [📱Mobile] [🪪Aadhar]              ║
║  [🚗Vehicle] [💳UPI]                ║
║                                      ║
║  [________________] [Search]         ║
╚══════════════════════════════════════╝
```

### Result Display (Multiple Results)
```
╔══════════════════════════════════════╗
║  🔍 Result for: 9574248115           ║
║                    [Result 1 of 2] ║
╠══════════════════════════════════════╣
║  📱 Name: John Doe                   ║
║  👨 Father Name: Richard Doe         ║
║  📧 Email: john@example.com          ║
║  🏠 Address: Mumbai, Maharashtra     ║
╚══════════════════════════════════════╝

╔══════════════════════════════════════╗
║  🔍 Result for: 9574248115           ║
║                    [Result 2 of 2] ║
╠══════════════════════════════════════╣
║  📱 Name: Jane Doe                   ║
║  👨 Father Name: Robert Doe          ║
║  📧 Email: jane@example.com          ║
║  🏠 Address: Delhi, India            ║
╚══════════════════════════════════════╝
```

## API Endpoints

The dashboard provides REST API endpoints:

### POST `/api/search`
Search for information

**Request:**
```json
{
  "query": "9876543210",
  "type": "mobile"  // optional, auto-detects if not provided
}
```

**Response:**
```json
{
  "success": true,
  "results": [
    {
      "name": "John Doe",
      "email": "john@example.com",
      ...
    },
    {
      "name": "Jane Doe",
      "email": "jane@example.com",
      ...
    }
  ],
  "type": "mobile",
  "count": 2
}
```

### GET `/api/stats`
Get dashboard statistics

**Response:**
```json
{
  "success": true,
  "users": 42
}
```

## Using the Dashboard

### Basic Search
1. Click on a search type (Mobile, Aadhar, Vehicle, or UPI)
2. Enter the query in the input field
3. Click "Search" or press Enter
4. View results instantly

### Auto-Detection
Simply paste/type your query without selecting a type - the dashboard will automatically detect what you're searching for!

### Keyboard Shortcuts
- **Enter** - Perform search
- **Escape** - Clear results (coming soon)

## Comparison with control.py

| Feature | control.py (Bot Control) | dashboard.js (Search Interface) |
|---------|-------------------------|--------------------------------|
| Purpose | Manage bot process | Perform searches |
| Port | 5000 | 3000 |
| Functionality | Start/Stop/Restart bot | Search database/API |
| Target Users | System administrators | End users/analysts |
| Data Display | Bot logs and status | Search results |

## Running Both Together

You can run both dashboards simultaneously:

```bash
# Terminal 1: Bot Control Panel
npm run control
# Opens on http://localhost:5000

# Terminal 2: Search Dashboard
npm run dashboard
# Opens on http://localhost:3000

# Terminal 3: Telegram Bot
npm start
# Runs the actual Telegram bot
```

## Production Deployment

### Using PM2
```bash
pm2 start dashboard.js --name search-dashboard
pm2 save
```

### Using Docker
```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install --production
COPY . .
EXPOSE 3000
CMD ["node", "dashboard.js"]
```

### Environment Variables
```bash
# .env file
DASHBOARD_PORT=3000
NODE_ENV=production
```

## Troubleshooting

### Port Already in Use
```bash
# Find process using port 3000
lsof -i :3000

# Kill the process
kill -9 <PID>

# Or use different port
DASHBOARD_PORT=3001 npm run dashboard
```

### No Results Showing
1. Check if `raw_data.txt` exists and is valid JSON
2. Verify API configuration in Firebase
3. Check console for errors: Press F12 in browser

### Dashboard Not Loading
```bash
# Verify Node.js is installed
node --version

# Reinstall dependencies
rm -rf node_modules
npm install

# Check if port is accessible
curl http://localhost:3000
```

## Security Recommendations

For production deployments:

1. **Add Authentication** - Use basic auth or OAuth
2. **Use HTTPS** - Never run HTTP in production
3. **Rate Limiting** - Prevent abuse with express-rate-limit
4. **Input Validation** - Already implemented
5. **CORS Protection** - Configure allowed origins
6. **Logging** - Add request logging with morgan

## Future Enhancements

Planned features:
- [ ] Export results to CSV/PDF
- [ ] Search history
- [ ] Advanced filters
- [ ] Bulk search capability
- [ ] Dark mode toggle
- [ ] API rate limiting dashboard
- [ ] User authentication system

## Support

For issues or questions:
1. Check this README
2. View browser console (F12) for errors
3. Check server logs in terminal
4. Verify `raw_data.txt` is valid JSON

---

**Made with ❤️ using Express.js and Vanilla JavaScript**

Enjoy the beautiful, functional OSINT search dashboard! 🚀
