#!/bin/bash
# Outreach Suite — One-Click Launcher
# Double-click this file in Finder to start the app

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

# Create .env from example if it doesn't exist
if [ ! -f ".env" ]; then
  cp .env.example .env
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
  echo "Setting up for the first time (this takes ~30 seconds)..."
  python3 -m venv venv
  source venv/bin/activate
  pip install -q -r requirements.txt
else
  source venv/bin/activate
fi

# Open browser after a short delay
sleep 1.5 && open http://localhost:5050 &

# Start the Flask app
python app.py
