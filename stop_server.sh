#!/bin/bash
# Script to stop the running bot control panel

echo "Stopping bot control panel server..."
pkill -f "python deploy.py"
pkill -f "python3 deploy.py"
echo "Server stopped."