# Ditto Talking Head Frontend Setup Guide

This guide will help you set up and run the React frontend for the Ditto Talking Head system.

## 🎯 Overview

The frontend integrates the complete pipeline:
1. **Image Upload** → Upload avatar image
2. **Chat Interface** → Send messages to AI
3. **Text-to-Speech** → Convert responses to audio
4. **Lip Sync Generation** → Create talking head video
5. **Real-time Display** → Show results with timing metrics

## 📋 Prerequisites

### Backend Requirements
- **Azure Chat/TTS Service**: https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io
  - `POST /api/chat` - Chat functionality
  - `POST /api/text_to_speech` - TTS conversion
- **Local Ditto Server**: http://localhost:8000
  - `POST /generate` - Lip sync generation

### Frontend Requirements
- Node.js (v16 or higher)
- npm or yarn package manager

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd fr
npm install
```

### 2. Start the Frontend
```bash
# Option 1: Use the startup script
./start_frontend.sh

# Option 2: Manual start
npm start
```

### 3. Access the Application
- Frontend: http://localhost:3000
- Chat/TTS Backend: https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io
- Lip Sync Backend: http://localhost:8000

## 📱 Usage Workflow

### Step 1: Upload Image
1. Click on the upload area
2. Select an image file (PNG, JPG, etc.)
3. The chat interface will appear automatically

### Step 2: Start Chatting
1. Type a message in the input field
2. Press Enter or click "Send"
3. Watch the processing steps in real-time

### Step 3: Monitor Processing
The application will show:
- ⏳ Current processing step
- ⏱️ Time taken for each API call
- 📊 Total pipeline time

### Step 4: View Results
- The generated lip-synced video appears automatically
- All timing information is logged to the console

## 🔧 API Integration Details

### Chat API (`/api/chat`) - Azure Hosted
```javascript
POST https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io/api/chat
{
  "message": "Hello!",
  "conversation_history": [],
  "language": "en-IN"
}
```

### TTS API (`/api/text_to_speech`) - Azure Hosted
```javascript
POST https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io/api/text_to_speech
{
  "text": "Response text",
  "voice_name": "en-IN-AaritNeural"
}
```

### Lip Sync API (`/generate`) - Local Server
```javascript
POST http://localhost:8000/generate
FormData:
- image: File (uploaded image)
- audio: File (generated audio from TTS)
```

## 📊 Performance Monitoring

### Console Logging
The application provides detailed console output:

```
📸 Image uploaded: avatar.jpg
💬 Sending chat message: Hello there!
⏱️ Chat API response time: 1250.45ms
🔊 Starting TTS for text: Hello! This is Aarit from Puravankara Limited. How are you today?
⏱️ TTS API response time: 2100.32ms
🎬 Starting lip sync generation
⏱️ Lip sync generation time: 3500.78ms
✅ Complete pipeline finished successfully!
📊 Processing times: {
  chat: "1250.45ms",
  tts: "2100.32ms", 
  lipSync: "3500.78ms",
  total: "6851.55ms"
}
```

### UI Indicators
- Real-time processing step display
- Progress indicators for each stage
- Timing breakdown in the interface

## 🎨 Customization

### Styling
- Edit `src/App.css` for component-specific styles
- Edit `src/index.css` for global styles
- Responsive design included for mobile devices

### API Configuration
Update the API base URL in `src/App.js`:
```javascript
const API_BASE = 'http://localhost:8000';
```

### Voice Selection
Change the default voice in the TTS call:
```javascript
voice_name: "en-IN-AaritNeural"  // Change this
```

## 🐛 Troubleshooting

### Common Issues

1. **CORS Errors**
   - Ensure backend CORS is configured for `http://localhost:3000`
   - Check that `allow_origins=["*"]` is set in FastAPI

2. **API Connection Failed**
   - Verify backend is running: `curl http://localhost:8000/health`
   - Check console for specific error messages

3. **File Upload Issues**
   - Ensure backend accepts `multipart/form-data`
   - Check file size limits

4. **TTS Audio Issues**
   - Verify TTS endpoint returns binary audio data
   - Check that `responseType: 'blob'` is used

5. **Video Generation Fails**
   - Check that both image and audio files are valid
   - Verify sufficient GPU memory for lip sync

### Debug Mode
Enable detailed logging by opening browser console (F12) and monitoring:
- Network tab for API calls
- Console tab for timing information
- Application tab for file handling

## 📁 Project Structure

```
fr/
├── public/
│   ├── index.html          # Main HTML template
│   └── manifest.json       # PWA manifest
├── src/
│   ├── App.js             # Main application logic
│   ├── App.css            # Component styles
│   ├── index.js           # React entry point
│   └── index.css          # Global styles
├── package.json           # Dependencies
├── start_frontend.sh      # Startup script
└── README.md             # Documentation
```

## 🔄 Development Workflow

### Making Changes
1. Edit files in `src/`
2. Changes auto-reload in development
3. Check console for errors

### Building for Production
```bash
npm run build
```

### Testing
```bash
npm test
```

## 🌟 Features

- ✅ Real-time processing visualization
- ✅ Responsive design (mobile-friendly)
- ✅ Error handling and user feedback
- ✅ Performance monitoring
- ✅ Automatic video playback
- ✅ Console logging for debugging
- ✅ CORS-ready for backend integration

## 📞 Support

If you encounter issues:
1. Check the console for error messages
2. Verify all backend endpoints are working
3. Ensure proper file formats (images: PNG/JPG, audio: WAV)
4. Check network connectivity between frontend and backend
