#!/bin/bash

echo "🧪 Testing Azure APIs"
echo "===================="

API_BASE="https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io"

echo ""
echo "1️⃣ Testing Chat API..."
echo "URL: $API_BASE/api/chat"

curl -X POST "$API_BASE/api/chat" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  -d '{
    "message": "Hello, this is a test",
    "conversation_history": [],
    "language": "en-IN"
  }' \
  --max-time 30 \
  --verbose

echo ""
echo ""
echo "2️⃣ Testing TTS API..."
echo "URL: $API_BASE/api/text_to_speech"

# First try to get JSON response to see any errors
echo "Trying JSON response first..."
curl -X POST "$API_BASE/api/text_to_speech" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  -d '{
    "text": "Testing of the api",
    "voice_name": "en-IN-AaritNeural"
  }' \
  --max-time 30 \
  --verbose

echo ""
echo ""
echo "Trying binary response..."
curl -X POST "$API_BASE/api/text_to_speech" \
  -H "Content-Type: application/json" \
  -H "Accept: audio/wav" \
  -d '{
    "text": "Testing of the api",
    "voice_name": "en-IN-AaritNeural"
  }' \
  --max-time 30 \
  --output test_audio.wav \
  --verbose

if [ -f "test_audio.wav" ]; then
    echo "✅ Audio file created: test_audio.wav ($(stat -c%s test_audio.wav) bytes)"
    file test_audio.wav
else
    echo "❌ No audio file created"
fi

echo ""
echo "🏁 Test complete!"
