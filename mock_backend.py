#!/usr/bin/env python3
"""
Mock Backend Server for Ditto Talking Head Demo
This server provides mock responses for testing the seamless video player
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import uvicorn
import os
import time
import asyncio

app = FastAPI(title="Mock Ditto Backend", version="1.0.0")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Mock Ditto Backend Server", "status": "running"}

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "message": "Mock backend is running",
        "model_loaded": True,
        "timestamp": time.time()
    }

@app.post("/generate")
async def generate_video(
    image: UploadFile = File(...),
    audio: UploadFile = File(...)
):
    """
    Mock video generation endpoint
    Returns a sample video file after a realistic delay
    """
    try:
        print(f"🎬 Mock: Received image: {image.filename} ({image.content_type})")
        print(f"🔊 Mock: Received audio: {audio.filename} ({audio.content_type})")
        
        # Simulate processing time
        print("🎬 Mock: Simulating video generation...")
        await asyncio.sleep(3)  # 3 second delay to simulate processing
        
        # Check if we have a test video file to return
        test_video_path = "test_result.mp4"
        if os.path.exists(test_video_path):
            print(f"✅ Mock: Returning test video: {test_video_path}")
            return FileResponse(
                test_video_path,
                media_type="video/mp4",
                filename="generated_video.mp4"
            )
        else:
            # If no test video exists, return the idle video as a placeholder
            idle_video_path = "fr/public/idle-video.mp4"
            if os.path.exists(idle_video_path):
                print(f"✅ Mock: Returning idle video as placeholder: {idle_video_path}")
                return FileResponse(
                    idle_video_path,
                    media_type="video/mp4",
                    filename="generated_video.mp4"
                )
            else:
                raise HTTPException(status_code=500, detail="No test video available")
                
    except Exception as e:
        print(f"❌ Mock: Error in generate endpoint: {e}")
        raise HTTPException(status_code=500, detail=f"Mock generation failed: {str(e)}")

@app.post("/api/tts_batch_lipsync")
async def tts_batch_lipsync(
    text: str,
    voice_name: str = "en-IN-AartiNeural",
    image: UploadFile = File(...)
):
    """
    Mock TTS + Lip Sync endpoint
    """
    try:
        print(f"🔊 Mock: TTS request - Text: {text[:50]}...")
        print(f"🎬 Mock: Image: {image.filename}")
        
        # Simulate processing time
        await asyncio.sleep(4)  # 4 second delay for TTS + lip sync
        
        # Return a test video
        test_video_path = "test_result.mp4"
        if os.path.exists(test_video_path):
            return FileResponse(
                test_video_path,
                media_type="video/mp4",
                filename="tts_lipsync_result.mp4"
            )
        else:
            idle_video_path = "fr/public/idle-video.mp4"
            if os.path.exists(idle_video_path):
                return FileResponse(
                    idle_video_path,
                    media_type="video/mp4",
                    filename="tts_lipsync_result.mp4"
                )
            else:
                raise HTTPException(status_code=500, detail="No test video available")
                
    except Exception as e:
        print(f"❌ Mock: Error in TTS batch lipsync: {e}")
        raise HTTPException(status_code=500, detail=f"Mock TTS failed: {str(e)}")

if __name__ == "__main__":
    print("🚀 Starting Mock Ditto Backend Server...")
    print("🌐 Server will be available at: http://localhost:8000")
    print("📚 API docs at: http://localhost:8000/docs")
    print("🎭 This is a MOCK server for testing the seamless video player")
    print("")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
