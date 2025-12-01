# Ditto Talking Head Frontend

A React frontend for the Ditto Talking Head system that integrates image upload, chat functionality, text-to-speech, and lip sync video generation.

## Features

- 📸 **Image Upload**: Upload an image to create your avatar
- 💬 **Chat Interface**: Chat with your avatar using AI
- 🔊 **Text-to-Speech**: Convert chat responses to speech
- 🎬 **Lip Sync**: Generate lip-synced videos in real-time
- ⏱️ **Performance Monitoring**: Real-time processing time logging
- 📱 **Responsive Design**: Works on desktop and mobile

## Prerequisites

- Node.js (v16 or higher)
- npm or yarn
- Ditto backend server running on port 8000

## Installation

1. Navigate to the frontend directory:
```bash
cd fr
```

2. Install dependencies:
```bash
npm install
```

## Running the Application

1. Make sure your Ditto backend server is running on port 8000
2. Start the React development server:
```bash
npm start
```

3. Open your browser and navigate to `http://localhost:3000`

## Usage Workflow

1. **Upload Image**: Click on the upload area and select an image file
2. **Start Chatting**: Once image is uploaded, the chat interface will appear
3. **Send Message**: Type a message and press Enter or click Send
4. **Watch Processing**: Monitor the real-time processing steps:
   - Chat API call
   - Text-to-Speech conversion
   - Lip sync video generation
5. **View Result**: The generated lip-synced video will appear automatically

## API Integration

The frontend integrates with these backend endpoints:

- `POST /api/chat` - Chat functionality
- `POST /api/text_to_speech` - Text-to-speech conversion
- `POST /generate` - Lip sync video generation

## Performance Monitoring

The application logs processing times for each step:
- Chat response time
- TTS processing time
- Lip sync generation time
- Total pipeline time

All timing information is displayed in the console and UI.

## Configuration

The API base URL is configured in `src/App.js`:
```javascript
const API_BASE = 'http://localhost:8000';
```

Modify this if your backend is running on a different host/port.

## File Structure

```
fr/
├── public/
│   ├── index.html
│   └── manifest.json
├── src/
│   ├── App.js          # Main application component
│   ├── App.css         # Application styles
│   ├── index.js        # React entry point
│   └── index.css       # Global styles
├── package.json        # Dependencies and scripts
└── README.md          # This file
```

## Troubleshooting

### Common Issues

1. **CORS Errors**: Make sure the backend has CORS enabled for `http://localhost:3000`
2. **API Connection**: Verify the backend server is running on port 8000
3. **File Upload Issues**: Check that the backend accepts multipart/form-data

### Console Logging

The application provides detailed console logging:
- 📸 Image upload events
- 💬 Chat message sending
- ⏱️ Processing time measurements
- ❌ Error messages
- ✅ Success confirmations

## Development

To modify the application:

1. Edit components in `src/App.js`
2. Update styles in `src/App.css` or `src/index.css`
3. The development server will automatically reload changes

## Building for Production

```bash
npm run build
```

This creates a `build/` directory with optimized production files.

## Dependencies

- React 18.2.0
- Axios for API calls
- React Scripts for development tools
