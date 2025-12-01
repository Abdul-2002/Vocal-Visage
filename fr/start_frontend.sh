#!/bin/bash

echo "🚀 Starting Ditto Frontend..."
echo "================================"

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
fi

# Check if backend is running
echo "🔍 Checking backend connection..."
if curl -s http://localhost:8001/health > /dev/null; then
    echo "✅ Backend is running on port 8001"
else
    echo "⚠️  Warning: Backend not detected on port 8001"
    echo "   Make sure to start the FastAPI server first:"
    echo "   python fastapi_server.py"
    echo ""
fi

echo "🌐 Starting React development server..."
echo "   Frontend will be available at: http://localhost:3000"
echo "   Backend should be running at: http://localhost:8001"
echo ""

npm start
