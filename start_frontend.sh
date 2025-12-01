#!/bin/bash

# Ditto Talking Head Frontend Startup Script

echo "🎨 Starting Ditto Talking Head Frontend..."

# Check if we're in the correct directory
if [ ! -d "fr" ]; then
    echo "❌ Error: 'fr' directory not found"
    echo "Please run this script from the project root directory"
    exit 1
fi

# Navigate to frontend directory
cd fr

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "📦 Installing frontend dependencies..."
    npm install
fi

# Check if build directory exists, if not create it
if [ ! -d "build" ]; then
    echo "🔨 Building frontend for production..."
    npm run build
fi

echo "🚀 Starting React development server..."
echo "🌐 Frontend will be available at: http://localhost:3000"
echo "🔗 Make sure the backend server is running at: http://localhost:8001"
echo ""
echo "Press Ctrl+C to stop the frontend server"

# Start the development server
npm start
