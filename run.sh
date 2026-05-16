#!/bin/bash
echo "Installing dependencies..."
pip install -r requirements.txt
echo ""
echo "Starting BipolarAssist server..."
echo "Open your browser at: http://localhost:5000"
echo ""
python app.py
