#!/usr/bin/env python3
"""
Simple Real-Time Streaming Server for Testing
This is a simplified version to demonstrate real-time lip sync streaming without full model dependencies
"""

import os
import tempfile
import uuid
import shutil
import time
import json
import base64
import requests
from typing import Optional, List
import asyncio
import threading

import numpy as np
from fastapi import FastAPI, File, UploadFile, HTTPException, Form, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Pydantic models for API requests/responses
class ChatRequest(BaseModel):
    message: str
    conversation_history: List[dict] = []
    language: str = "en-IN"

class ChatResponse(BaseModel):
    response: str

class TTSRequest(BaseModel):
    text: str
    voice_name: str = "en-IN-AartiNeural"

class StreamingRequest(BaseModel):
    audio_chunk: str  # base64 encoded audio chunk
    is_final: bool = False

# FastAPI app
app = FastAPI(
    title="Simple Ditto Streaming API",
    description="Simplified API for testing real-time lip sync streaming",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global streaming session storage
streaming_sessions = {}

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "Simple Ditto Streaming API",
        "status": "running",
        "model_loaded": True  # Simplified for testing
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "model_initialized": True,  # Simplified for testing
        "streaming_ready": True
    }

# Proxy endpoints for Azure APIs to handle CORS
AZURE_API_BASE = "https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io"

@app.post("/api/chat")
async def chat_proxy(request: ChatRequest):
    """Proxy endpoint for Azure chat API to handle CORS"""
    try:
        print(f"🔄 Proxying chat request to Azure: {request.message}")

        response = requests.post(
            f"{AZURE_API_BASE}/api/chat",
            json={
                "message": request.message,
                "conversation_history": request.conversation_history,
                "language": request.language
            },
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            return response.json()
        else:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Azure chat API error: {response.text}"
            )

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Failed to connect to Azure chat API: {str(e)}")

@app.post("/api/text_to_speech")
async def tts_proxy(request: TTSRequest):
    """Proxy endpoint for Azure TTS API to handle CORS"""
    try:
        print(f"🔄 Proxying TTS request to Azure: {request.text[:50]}...")

        response = requests.post(
            f"{AZURE_API_BASE}/api/text_to_speech",
            json={
                "text": request.text,
                "voice_name": request.voice_name
            },
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            # Return the audio data as binary response
            return Response(
                content=response.content,
                media_type="audio/wav",
                headers={"Content-Disposition": "attachment; filename=speech.wav"}
            )
        else:
            # Try to get error message
            try:
                error_data = response.json()
                error_msg = error_data.get("detail", response.text)
            except:
                error_msg = response.text

            raise HTTPException(
                status_code=response.status_code,
                detail=f"Azure TTS API error: {error_msg}"
            )

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Failed to connect to Azure TTS API: {str(e)}")

@app.post("/start_streaming")
async def start_streaming_session(
    image: UploadFile = File(..., description="Source image file for lip sync"),
):
    """
    Start a new real-time streaming session
    Returns a session_id for subsequent streaming requests
    """
    # Validate file type
    if not image.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="Image file must be an image type")

    # Create session
    session_id = str(uuid.uuid4())[:8]
    temp_dir = tempfile.mkdtemp()

    try:
        # Save image
        image_path = os.path.join(temp_dir, f"source_{session_id}.{image.filename.split('.')[-1]}")
        with open(image_path, "wb") as f:
            content = await image.read()
            f.write(content)

        # Store session (simplified - no actual model initialization)
        streaming_sessions[session_id] = {
            "temp_dir": temp_dir,
            "image_path": image_path,
            "frame_count": 0,
            "created_at": time.time(),
            "status": "ready"
        }

        print(f"🎬 Started streaming session: {session_id}")

        return {
            "session_id": session_id,
            "status": "ready",
            "message": "Streaming session initialized (demo mode)"
        }

    except Exception as e:
        # Clean up on error
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Failed to start streaming session: {str(e)}")

@app.post("/stream_audio")
async def stream_audio_chunk(
    session_id: str = Form(...),
    audio_chunk: UploadFile = File(..., description="Audio chunk (WebM/WAV format, ~200ms)"),
    is_final: bool = Form(False, description="Whether this is the final chunk")
):
    """
    Process an audio chunk and return the corresponding video frame
    This is a simplified version for testing the streaming concept
    """
    if session_id not in streaming_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = streaming_sessions[session_id]

    try:
        # Read audio chunk
        audio_data = await audio_chunk.read()
        audio_size = len(audio_data)

        # Log audio chunk details for debugging
        print(f"🎤 Received audio chunk: {audio_size} bytes, content-type: {audio_chunk.content_type}, filename: {audio_chunk.filename}")

        # Validate audio data
        if audio_size == 0:
            print(f"⚠️ Empty audio chunk received for session {session_id}")
            return {
                "session_id": session_id,
                "status": "processing",
                "frame_count": session["frame_count"],
                "message": "Empty audio chunk - skipping",
                "processing_time_ms": 0
            }

        # Save audio chunk for debugging (optional)
        chunk_path = os.path.join(session["temp_dir"], f"chunk_{session['frame_count'] + 1}.webm")
        with open(chunk_path, "wb") as f:
            f.write(audio_data)

        # Simulate processing time (in real implementation, this would be lip sync generation)
        await asyncio.sleep(0.05)  # 50ms processing time simulation (faster for real-time)

        session["frame_count"] += 1

        # Simulate frame generation (in real implementation, this would be actual lip sync frames)
        frame_data = {
            "frame_id": session["frame_count"],
            "timestamp": time.time(),
            "audio_chunk_size": audio_size,
            "processing_time_ms": 50,
            "audio_format": audio_chunk.content_type or "unknown"
        }

        print(f"🎬 Processed audio chunk {session['frame_count']} ({audio_size} bytes) for session {session_id}")

        if is_final:
            session["status"] = "completed"
            print(f"🎬 Streaming session {session_id} completed with {session['frame_count']} frames")

            return {
                "session_id": session_id,
                "status": "completed",
                "frame_count": session["frame_count"],
                "message": f"Streaming session completed with {session['frame_count']} frames",
                "processing_time_ms": 50  # Simulated
            }
        else:
            return {
                "session_id": session_id,
                "status": "processing",
                "frame_count": session["frame_count"],
                "message": f"Processed chunk {session['frame_count']}",
                "processing_time_ms": 50,  # Simulated
                "frame_data": frame_data  # Include frame info for frontend
            }

    except Exception as e:
        print(f"❌ Error processing audio chunk for session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to process audio chunk: {str(e)}")

@app.delete("/stop_streaming/{session_id}")
async def stop_streaming_session(session_id: str):
    """Stop and clean up a streaming session"""
    if session_id not in streaming_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = streaming_sessions[session_id]

    try:
        # Clean up temp directory
        shutil.rmtree(session["temp_dir"], ignore_errors=True)
        
        # Remove from sessions
        del streaming_sessions[session_id]
        
        print(f"🛑 Stopped streaming session: {session_id}")
        
        return {
            "session_id": session_id,
            "status": "stopped",
            "message": "Streaming session stopped and cleaned up"
        }
        
    except Exception as e:
        # Force cleanup
        try:
            shutil.rmtree(session["temp_dir"], ignore_errors=True)
            del streaming_sessions[session_id]
        except:
            pass
        raise HTTPException(status_code=500, detail=f"Error stopping session: {str(e)}")

@app.get("/streaming_sessions")
async def list_streaming_sessions():
    """List all active streaming sessions"""
    return {
        "active_sessions": len(streaming_sessions),
        "sessions": {
            sid: {
                "status": session["status"],
                "frame_count": session["frame_count"],
                "created_at": session["created_at"],
                "duration": time.time() - session["created_at"]
            }
            for sid, session in streaming_sessions.items()
        }
    }

@app.websocket("/ws/stream/{session_id}")
async def websocket_stream(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for real-time audio streaming"""
    await websocket.accept()
    print(f"🔌 WebSocket connected for session: {session_id}")

    if session_id not in streaming_sessions:
        await websocket.send_text(json.dumps({
            "type": "error",
            "message": "Session not found"
        }))
        await websocket.close()
        return

    session = streaming_sessions[session_id]

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message = json.loads(data)

            print(f"🔌 Received WebSocket message: {message.get('type', 'unknown')}")

            if message["type"] == "audio_chunk":
                # Process audio chunk
                audio_data = base64.b64decode(message["audio_data"])
                audio_size = len(audio_data)

                print(f"🎤 Processing WebSocket audio chunk: {audio_size} bytes")

                # Save audio chunk for debugging
                session["frame_count"] += 1
                chunk_path = os.path.join(session["temp_dir"], f"ws_chunk_{session['frame_count']}.webm")
                with open(chunk_path, "wb") as f:
                    f.write(audio_data)

                # Simulate processing (in real implementation, this would generate lip sync frames)
                await asyncio.sleep(0.02)  # 20ms processing time

                # Send frame data back to client
                frame_response = {
                    "type": "frame_data",
                    "frame_id": session["frame_count"],
                    "timestamp": time.time(),
                    "audio_chunk_size": audio_size,
                    "processing_time_ms": 20,
                    "session_id": session_id
                }

                await websocket.send_text(json.dumps(frame_response))
                print(f"🎬 Sent frame {session['frame_count']} via WebSocket")

            elif message["type"] == "audio_end":
                # Handle end of audio stream
                print(f"🎤 Audio stream ended for session {session_id}")
                session["status"] = "completed"

                end_response = {
                    "type": "stream_complete",
                    "session_id": session_id,
                    "total_frames": session["frame_count"],
                    "message": "Audio stream processing completed"
                }

                await websocket.send_text(json.dumps(end_response))

            elif message["type"] == "stop":
                # Handle stop request
                print(f"🛑 Stop request received for session {session_id}")
                break

            else:
                # Unknown message type
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": f"Unknown message type: {message.get('type', 'none')}"
                }))

    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnected for session: {session_id}")
    except Exception as e:
        print(f"❌ WebSocket error for session {session_id}: {str(e)}")
        try:
            await websocket.send_text(json.dumps({
                "type": "error",
                "message": f"Server error: {str(e)}"
            }))
        except:
            pass
    finally:
        print(f"🔌 WebSocket connection closed for session: {session_id}")

if __name__ == "__main__":
    print("🚀 Starting Simple Ditto Streaming Server...")
    print("📝 This is a simplified version for testing real-time streaming concepts")
    print("🔗 Server will be available at: http://localhost:8001")
    print("📚 API docs at: http://localhost:8001/docs")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8001,
        log_level="info"
    )
