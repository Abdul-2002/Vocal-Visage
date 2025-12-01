#!/usr/bin/env python3
"""
FastAPI server for Ditto Talking Head Synthesis
Loads the model once at startup for fast inference
"""

import os
import tempfile
import uuid
import shutil
import subprocess
from pathlib import Path
from typing import Optional, List
import asyncio
import threading
import time
import json
import base64
import requests

import librosa
import math
import numpy as np
import torch
import pickle
from fastapi import FastAPI, File, UploadFile, HTTPException, Form, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from stream_pipeline_offline import StreamSDK
from stream_pipeline_online import StreamSDK as StreamSDKOnline


# Pydantic models for API requests/responses
class ChatRequest(BaseModel):
    message: str
    conversation_history: List[dict] = []
    language: str = "en-IN"

class ChatResponse(BaseModel):
    response: str

class TTSRequest(BaseModel):
    text: str
    voice_name: str = "en-IN-AaritNeural"

class TTSResponse(BaseModel):
    audio_data: str  # base64 encoded audio

class StreamingRequest(BaseModel):
    audio_chunk: str  # base64 encoded audio chunk
    is_final: bool = False


class DittoModel:
    """Singleton class to hold the loaded Ditto model"""
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def initialize(self, data_root: str, cfg_pkl: str):
        """Initialize the model (called once at startup)"""
        if self._initialized:
            return
            
        print("🚀 Loading Ditto model...")
        start_time = time.time()
        
        self.data_root = data_root
        self.cfg_pkl = cfg_pkl
        
        # Load the model
        self.sdk = StreamSDK(cfg_pkl, data_root)
        
        self._initialized = True
        load_time = time.time() - start_time
        print(f"✅ Ditto model loaded successfully in {load_time:.2f} seconds")
    
    def is_initialized(self):
        return self._initialized
    
    def get_sdk(self):
        """Get a fresh SDK instance for inference"""
        if not self._initialized:
            raise RuntimeError("Model not initialized")
        # Return a new SDK instance for each request to avoid threading issues
        return StreamSDK(self.cfg_pkl, self.data_root)


# Global model instance
model = DittoModel()

# FastAPI app
app = FastAPI(
    title="Ditto Talking Head API",
    description="API for generating talking head videos using Ditto",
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


def load_pkl(pkl_path: str):
    """Load pickle file"""
    with open(pkl_path, "rb") as f:
        return pickle.load(f)


async def process_ditto_inference(
    sdk: StreamSDK, 
    audio_path: str, 
    source_path: str, 
    output_path: str, 
    more_kwargs: dict = {}
):
    """Process Ditto inference in a separate thread to avoid blocking"""
    
    def run_inference():
        try:
            setup_kwargs = more_kwargs.get("setup_kwargs", {})
            run_kwargs = more_kwargs.get("run_kwargs", {})

            sdk.setup(source_path, output_path, **setup_kwargs)

            audio, sr = librosa.core.load(audio_path, sr=16000)
            num_f = math.ceil(len(audio) / 16000 * 25)

            fade_in = run_kwargs.get("fade_in", -1)
            fade_out = run_kwargs.get("fade_out", -1)
            ctrl_info = run_kwargs.get("ctrl_info", {})
            sdk.setup_Nd(N_d=num_f, fade_in=fade_in, fade_out=fade_out, ctrl_info=ctrl_info)

            online_mode = sdk.online_mode
            if online_mode:
                chunksize = run_kwargs.get("chunksize", (3, 5, 2))
                audio = np.concatenate([np.zeros((chunksize[0] * 640,), dtype=np.float32), audio], 0)
                split_len = int(sum(chunksize) * 0.04 * 16000) + 80
                for i in range(0, len(audio), chunksize[1] * 640):
                    audio_chunk = audio[i:i + split_len]
                    if len(audio_chunk) < split_len:
                        audio_chunk = np.pad(audio_chunk, (0, split_len - len(audio_chunk)), mode="constant")
                    sdk.run_chunk(audio_chunk, chunksize)
            else:
                aud_feat = sdk.wav2feat.wav2feat(audio)
                sdk.audio2motion_queue.put(aud_feat)
            
            sdk.close()

            # Combine video and audio using ffmpeg
            cmd = f'ffmpeg -loglevel error -y -i "{sdk.tmp_output_path}" -i "{audio_path}" -map 0:v -map 1:a -c:v copy -c:a aac "{output_path}"'
            os.system(cmd)
            
            return True
        except Exception as e:
            print(f"Error in inference: {e}")
            return False
    
    # Run inference in thread pool to avoid blocking
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, run_inference)
    return result


@app.on_event("startup")
async def startup_event():
    """Initialize the model on startup"""
    data_root = os.getenv("DITTO_DATA_ROOT", "./checkpoints/ditto_trt_Ampere_Plus")
    cfg_pkl = os.getenv("DITTO_CFG_PKL", "./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl")

    # Force model initialization - no debug mode for production
    print("🚀 Initializing Ditto model for real-time lip sync...")
    print(f"📁 Data root: {data_root}")
    print(f"⚙️  Config: {cfg_pkl}")

    if not os.path.exists(data_root):
        print(f"❌ Error: Data root not found: {data_root}")
        print("Please ensure checkpoints are downloaded and DITTO_DATA_ROOT is set correctly")
        raise RuntimeError(f"Data root not found: {data_root}")

    if not os.path.exists(cfg_pkl):
        print(f"❌ Error: Config file not found: {cfg_pkl}")
        print("Please ensure checkpoints are downloaded and DITTO_CFG_PKL is set correctly")
        raise RuntimeError(f"Config file not found: {cfg_pkl}")

    try:
        # Ensure we're running in the correct conda environment
        import sys
        conda_env = os.environ.get('CONDA_DEFAULT_ENV', 'unknown')
        print(f"🐍 Running in conda environment: {conda_env}")

        if conda_env != 'ditto':
            print("⚠️  WARNING: Not running in 'ditto' conda environment!")
            print("   Please activate the 'ditto' environment: conda activate ditto")

        # Check CUDA availability
        import torch
        if torch.cuda.is_available():
            print(f"🚀 CUDA available: {torch.cuda.get_device_name(0)}")
            print(f"🚀 CUDA version: {torch.version.cuda}")
        else:
            print("❌ CUDA not available - model may not work properly")

        model.initialize(data_root, cfg_pkl)
        print("✅ Ditto model initialized successfully for real-time lip sync")

    except Exception as e:
        print(f"❌ Failed to initialize model: {e}")
        import traceback
        traceback.print_exc()
        raise RuntimeError(f"Model initialization failed: {e}")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "Ditto Talking Head API",
        "status": "running",
        "model_loaded": model.is_initialized()
    }


@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy" if model.is_initialized() else "model_not_loaded",
        "model_initialized": model.is_initialized(),
        "torch_cuda_available": torch.cuda.is_available(),
        "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    }


@app.post("/generate")
async def generate_talking_head(
    image: UploadFile = File(..., description="Source image file (PNG, JPG, etc.)"),
    audio: UploadFile = File(..., description="Audio file (WAV format preferred)"),
    output_filename: Optional[str] = Form(None, description="Custom output filename (without extension)")
):
    """
    Generate a talking head video from an image and audio file
    
    Args:
        image: Source image file
        audio: Audio file (will be converted to 16kHz WAV)
        output_filename: Optional custom filename for output
    
    Returns:
        Generated MP4 video file
    """
    
    if not model.is_initialized():
        raise HTTPException(status_code=503, detail="Model not initialized")
    
    # Validate file types
    if not image.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="Image file must be an image type")
    
    # Create temporary directory for this request
    temp_dir = tempfile.mkdtemp()
    request_id = str(uuid.uuid4())[:8]
    
    try:
        # Save uploaded files
        image_path = os.path.join(temp_dir, f"source_{request_id}.{image.filename.split('.')[-1]}")
        audio_path = os.path.join(temp_dir, f"audio_{request_id}.wav")
        
        # Save image
        with open(image_path, "wb") as f:
            content = await image.read()
            f.write(content)
        
        # Save and convert audio to WAV if needed
        audio_content = await audio.read()
        with open(audio_path, "wb") as f:
            f.write(audio_content)
        
        # Convert audio to 16kHz WAV using librosa and soundfile
        try:
            audio_data, sr = librosa.load(audio_path, sr=16000)
            import soundfile as sf
            sf.write(audio_path, audio_data, 16000)
        except Exception as e:
            print(f"Audio conversion warning: {e}")
        
        # Generate output filename
        if output_filename:
            output_filename = output_filename.replace('.mp4', '') + '.mp4'
        else:
            output_filename = f"result_{request_id}.mp4"
        
        output_path = os.path.join(temp_dir, output_filename)
        
        # Get fresh SDK instance for this request
        sdk = model.get_sdk()
        
        # Run inference
        success = await process_ditto_inference(sdk, audio_path, image_path, output_path)
        
        if not success or not os.path.exists(output_path):
            raise HTTPException(status_code=500, detail="Failed to generate video")
        
        # Return the generated video file
        def cleanup_temp_dir():
            shutil.rmtree(temp_dir, ignore_errors=True)

        return FileResponse(
            path=output_path,
            media_type="video/mp4",
            filename=output_filename,
            background=cleanup_temp_dir
        )
        
    except Exception as e:
        # Clean up temp directory on error
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Error generating video: {str(e)}")


# Proxy endpoints for Azure APIs to handle CORS
AZURE_API_BASE = "https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io"

@app.post("/api/chat")
async def chat_proxy(request: ChatRequest):
    """
    Proxy endpoint for Azure chat API to handle CORS
    """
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
    """
    Proxy endpoint for Azure TTS API to handle CORS
    """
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


@app.post("/api/tts_with_lipsync")
async def tts_with_lipsync(
    text: str = Form(...),
    voice_name: str = Form(...),
    session_id: str = Form(...)
):
    """
    Enhanced TTS endpoint that automatically triggers real-time lip sync
    This endpoint combines TTS generation with immediate lip sync streaming
    """
    try:
        print(f"🎬 TTS with lip sync request for session {session_id}: {text[:50]}...")

        # Check if session exists
        if session_id not in streaming_sessions:
            raise HTTPException(status_code=404, detail="Streaming session not found")

        session = streaming_sessions[session_id]

        # Get TTS audio from Azure
        print(f"🔊 Getting TTS audio from Azure...")
        response = requests.post(
            f"{AZURE_API_BASE}/api/text_to_speech",
            json={
                "text": text,
                "voice_name": voice_name
            },
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code != 200:
            try:
                error_data = response.json()
                error_msg = error_data.get("detail", response.text)
            except:
                error_msg = response.text
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Azure TTS API error: {error_msg}"
            )

        # Save TTS audio to session temp directory
        audio_data = response.content
        tts_audio_path = os.path.join(session["temp_dir"], f"tts_audio_{int(time.time())}.wav")

        with open(tts_audio_path, "wb") as f:
            f.write(audio_data)

        print(f"🎵 TTS audio saved: {len(audio_data)} bytes")

        # Process audio for streaming lip sync
        await process_tts_for_streaming(session_id, tts_audio_path)

        # Return the audio for frontend playback
        return Response(
            content=audio_data,
            media_type="audio/wav",
            headers={
                "Content-Disposition": "attachment; filename=speech.wav",
                "X-Session-ID": session_id,
                "X-Lipsync-Status": "processing"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ TTS with lip sync error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"TTS with lip sync failed: {str(e)}")


@app.post("/api/tts_batch_lipsync")
async def tts_batch_lipsync(
    text: str = Form(...),
    voice_name: str = Form(...),
    image: UploadFile = File(...)
):
    """
    TTS endpoint that generates audio and creates lip sync video using batch processing
    This bypasses real-time streaming issues and provides reliable lip sync generation
    """
    try:
        print(f"🎬 TTS batch lip sync request: {text[:50]}...")

        # Step 1: Generate TTS audio using Azure
        print(f"🔊 Generating TTS audio with Azure...")
        tts_url = "https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io/api/tts"

        tts_payload = {
            "text": text,
            "voice_name": voice_name
        }

        tts_response = requests.post(tts_url, json=tts_payload, timeout=30)

        if tts_response.status_code != 200:
            raise HTTPException(
                status_code=tts_response.status_code,
                detail=f"TTS generation failed: {tts_response.text}"
            )

        audio_data = tts_response.content
        print(f"🎵 TTS audio generated: {len(audio_data)} bytes")

        # Step 2: Create temporary files for processing
        temp_dir = tempfile.mkdtemp()
        request_id = str(uuid.uuid4())[:8]

        # Save image
        image_path = os.path.join(temp_dir, f"image_{request_id}.png")
        with open(image_path, 'wb') as f:
            f.write(await image.read())

        # Save audio
        audio_path = os.path.join(temp_dir, f"audio_{request_id}.wav")
        with open(audio_path, 'wb') as f:
            f.write(audio_data)

        # Convert audio to proper format
        try:
            audio_data_processed, sr = librosa.load(audio_path, sr=16000)
            import soundfile as sf
            sf.write(audio_path, audio_data_processed, 16000)
            print(f"🔊 Audio converted to 16kHz: {len(audio_data_processed)} samples")
        except Exception as e:
            print(f"Audio conversion warning: {e}")

        # Step 3: Generate lip sync video using batch processing
        output_filename = f"tts_lipsync_{request_id}.mp4"
        output_path = os.path.join(temp_dir, output_filename)

        # Get fresh SDK instance for this request
        sdk = model.get_sdk()

        # Run inference
        success = await process_ditto_inference(sdk, audio_path, image_path, output_path)

        if not success or not os.path.exists(output_path):
            raise HTTPException(status_code=500, detail="Failed to generate lip sync video")

        print(f"✅ TTS lip sync video generated: {output_path}")

        # Return the generated video file
        def cleanup_temp_dir():
            shutil.rmtree(temp_dir, ignore_errors=True)

        return FileResponse(
            path=output_path,
            media_type="video/mp4",
            filename=output_filename,
            background=cleanup_temp_dir
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ TTS batch lip sync error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"TTS batch lip sync failed: {str(e)}")


async def process_tts_for_streaming(session_id: str, audio_path: str):
    """
    Process TTS audio for real-time streaming lip sync
    """
    try:
        session = streaming_sessions[session_id]
        sdk = session["sdk"]

        if session.get("debug_mode", False):
            print(f"🐛 Debug mode: skipping TTS audio processing for session {session_id}")
            return

        print(f"🎬 Processing TTS audio for streaming: {audio_path}")

        # Load and process audio
        audio_array, sr = librosa.load(audio_path, sr=16000)
        print(f"🎵 Loaded TTS audio: {len(audio_array)} samples at {sr}Hz, duration: {len(audio_array)/sr:.2f}s")

        # Split audio into chunks for real-time processing
        chunk_duration = 0.5  # 500ms chunks
        chunk_size = int(chunk_duration * sr)

        chunks = []
        for i in range(0, len(audio_array), chunk_size):
            chunk = audio_array[i:i + chunk_size]
            if len(chunk) > 1600:  # At least 0.1 seconds
                chunks.append(chunk)

        print(f"🎬 Split TTS audio into {len(chunks)} chunks for streaming")

        # Process chunks sequentially to generate lip sync frames
        for i, chunk in enumerate(chunks):
            try:
                print(f"🎬 Processing TTS chunk {i+1}/{len(chunks)}: {len(chunk)} samples")

                # Process chunk with SDK
                chunksize = (3, 5, 2)
                sdk.run_chunk(chunk, chunksize)
                session["frame_count"] += 1

                print(f"✅ TTS chunk {i+1} processed successfully, frame count: {session['frame_count']}")

                # Small delay to simulate real-time processing
                await asyncio.sleep(0.1)

            except Exception as e:
                print(f"❌ Error processing TTS chunk {i+1}: {e}")
                continue

        print(f"🎬 TTS audio processing completed for session {session_id}")

    except Exception as e:
        print(f"❌ TTS streaming processing error: {e}")
        import traceback
        traceback.print_exc()


# Global streaming session storage
streaming_sessions = {}
MAX_CONCURRENT_SESSIONS = 2  # Limit concurrent sessions to prevent GPU OOM
SESSION_TIMEOUT = 300  # 5 minutes timeout for inactive sessions


async def safe_websocket_send(websocket, message):
    """Safely send a message via WebSocket with connection state checking"""
    try:
        if hasattr(websocket, 'client_state') and websocket.client_state.name == 'CONNECTED':
            await websocket.send_json(message)
            return True
        else:
            print(f"⚠️ WebSocket not connected, cannot send message: {message.get('type', 'unknown')}")
            return False
    except Exception as e:
        print(f"⚠️ Failed to send WebSocket message: {e}")
        return False


async def cleanup_old_sessions():
    """Clean up old or inactive sessions to free GPU memory"""
    current_time = time.time()
    sessions_to_remove = []

    # Find sessions to remove (old or if we have too many)
    for session_id, session in streaming_sessions.items():
        session_age = current_time - session["created_at"]
        if session_age > SESSION_TIMEOUT:
            sessions_to_remove.append(session_id)

    # If we still have too many sessions, remove the oldest ones
    if len(streaming_sessions) - len(sessions_to_remove) >= MAX_CONCURRENT_SESSIONS:
        remaining_sessions = {k: v for k, v in streaming_sessions.items() if k not in sessions_to_remove}
        sorted_sessions = sorted(remaining_sessions.items(), key=lambda x: x[1]["created_at"])

        # Remove oldest sessions to get under the limit
        sessions_to_keep = MAX_CONCURRENT_SESSIONS - 1  # Keep one slot for new session
        if len(sorted_sessions) > sessions_to_keep:
            for session_id, _ in sorted_sessions[:-sessions_to_keep]:
                sessions_to_remove.append(session_id)

    # Clean up sessions
    for session_id in sessions_to_remove:
        if session_id in streaming_sessions:
            session = streaming_sessions[session_id]
            try:
                print(f"🧹 Cleaning up old session: {session_id}")
                # Close SDK to free GPU memory
                if hasattr(session["sdk"], "close"):
                    session["sdk"].close()
                # Clean up temp directory
                shutil.rmtree(session["temp_dir"], ignore_errors=True)
                # Remove from sessions
                del streaming_sessions[session_id]
                print(f"✅ Session {session_id} cleaned up successfully")
            except Exception as e:
                print(f"⚠️ Error cleaning up session {session_id}: {e}")
                # Force removal even if cleanup failed
                try:
                    del streaming_sessions[session_id]
                except:
                    pass

    if sessions_to_remove:
        print(f"🧹 Cleaned up {len(sessions_to_remove)} old sessions")
        # Force garbage collection to free memory
        import gc
        gc.collect()

@app.post("/start_streaming")
async def start_streaming_session(
    image: UploadFile = File(..., description="Source image file for lip sync"),
):
    """
    Start a new real-time streaming session
    Returns a session_id for subsequent streaming requests
    """
    # Check if model is initialized, if not run in debug mode
    debug_mode = not model.is_initialized()

    if debug_mode:
        print("🐛 Running streaming session in debug mode (no model)")

    # Validate file type
    if not image.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="Image file must be an image type")

    # Clean up old sessions to free GPU memory
    await cleanup_old_sessions()

    # Check if we can create a new session
    if len(streaming_sessions) >= MAX_CONCURRENT_SESSIONS:
        raise HTTPException(
            status_code=429,
            detail=f"Maximum concurrent sessions ({MAX_CONCURRENT_SESSIONS}) reached. Please try again later."
        )

    # Create session
    session_id = str(uuid.uuid4())[:8]
    temp_dir = tempfile.mkdtemp()

    try:
        # Save image
        image_path = os.path.join(temp_dir, f"source_{session_id}.{image.filename.split('.')[-1]}")
        with open(image_path, "wb") as f:
            content = await image.read()
            f.write(content)

        sdk = None
        if not debug_mode:
            # Initialize streaming SDK with online mode using the correct config
            print(f"🎬 Initializing StreamSDKOnline for session {session_id}")

            # Use the online configuration file
            online_cfg_pkl = "./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt_online.pkl"
            if os.path.exists(online_cfg_pkl):
                print(f"🎬 Using online config: {online_cfg_pkl}")
                sdk = StreamSDKOnline(online_cfg_pkl, model.data_root)
            else:
                print(f"⚠️ Online config not found, using default config")
                sdk = StreamSDKOnline(model.cfg_pkl, model.data_root)

            # Setup for streaming (online mode)
            output_dir = os.path.join(temp_dir, "frames")
            os.makedirs(output_dir, exist_ok=True)

            setup_kwargs = {
                "online_mode": True,
                "fade_in": -1,
                "fade_out": -1,
            }

            print(f"🎬 Setting up SDK with image: {image_path}, output: {output_dir}")
            sdk.setup(image_path, output_dir, **setup_kwargs)

            # Initialize the streaming pipeline with a dummy audio setup
            # This ensures all worker threads are started
            print("🎬 Initializing streaming pipeline...")
            try:
                # Setup with minimal audio duration to initialize the pipeline
                sdk.setup_Nd(N_d=25, fade_in=-1, fade_out=-1, ctrl_info={})  # 1 second at 25fps
                print("✅ Streaming pipeline initialized successfully")
            except Exception as e:
                print(f"⚠️ Pipeline initialization warning: {e}")
                # Continue anyway, as this might not be critical
        else:
            # Debug mode - create dummy output directory
            output_dir = os.path.join(temp_dir, "frames")
            os.makedirs(output_dir, exist_ok=True)
            print("🐛 Debug mode: created dummy output directory")

        # Store session with audio buffering
        streaming_sessions[session_id] = {
            "sdk": sdk,
            "temp_dir": temp_dir,
            "image_path": image_path,
            "output_dir": output_dir,
            "frame_count": 0,
            "created_at": time.time(),
            "debug_mode": debug_mode,
            "audio_buffer": [],  # Buffer for accumulating audio chunks
            "buffer_size": 0,    # Total size of buffered audio
            "last_process_time": time.time()  # Track processing timing
        }

        print(f"🎬 Started streaming session: {session_id} (debug_mode: {debug_mode})")

        return {
            "session_id": session_id,
            "status": "ready",
            "message": f"Streaming session initialized {'(debug mode)' if debug_mode else ''}"
        }

    except Exception as e:
        # Clean up on error
        shutil.rmtree(temp_dir, ignore_errors=True)
        print(f"❌ Failed to start streaming session {session_id}: {str(e)}")
        import traceback
        traceback.print_exc()

        # Check if it's a CUDA OOM error
        error_msg = str(e).lower()
        if "out of memory" in error_msg or "cuda" in error_msg:
            # Try to clean up more aggressively
            print("🧹 CUDA OOM detected, performing aggressive cleanup...")
            await cleanup_old_sessions()
            import gc
            gc.collect()
            raise HTTPException(
                status_code=507,
                detail="GPU memory exhausted. Please try again in a moment after cleanup."
            )
        else:
            raise HTTPException(status_code=500, detail=f"Failed to start streaming session: {str(e)}")


@app.post("/stream_audio")
async def stream_audio_chunk(
    session_id: str = Form(...),
    audio_chunk: UploadFile = File(..., description="Audio chunk (WebM/WAV format, ~500ms)"),
    is_final: bool = Form(False, description="Whether this is the final chunk")
):
    """
    Process an audio chunk and return the corresponding video frame
    """
    if session_id not in streaming_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = streaming_sessions[session_id]
    sdk = session["sdk"]

    try:
        # Read audio chunk
        audio_data = await audio_chunk.read()
        print(f"🎬 Received audio chunk: {len(audio_data)} bytes, content_type: {audio_chunk.content_type}")

        # Save audio chunk to temporary file for conversion
        temp_audio_path = os.path.join(session["temp_dir"], f"chunk_{session['frame_count']}.webm")
        with open(temp_audio_path, "wb") as f:
            f.write(audio_data)

        # Convert WebM to WAV using ffmpeg
        wav_path = os.path.join(session["temp_dir"], f"chunk_{session['frame_count']}.wav")
        conversion_cmd = f'ffmpeg -loglevel error -y -i "{temp_audio_path}" -ar 16000 -ac 1 -f wav "{wav_path}"'

        conversion_result = os.system(conversion_cmd)
        if conversion_result != 0:
            print(f"⚠️ Audio conversion failed, trying direct processing...")
            # Fallback: try to process the raw audio data
            try:
                # Try to load the audio directly with librosa
                audio_array, sr = librosa.load(temp_audio_path, sr=16000)
                print(f"✅ Direct audio loading successful: {len(audio_array)} samples at {sr}Hz")
            except Exception as e:
                print(f"❌ Direct audio loading failed: {e}")
                raise HTTPException(status_code=400, detail=f"Failed to process audio chunk: {str(e)}")
        else:
            # Load converted WAV file
            try:
                audio_array, sr = librosa.load(wav_path, sr=16000)
                print(f"✅ Audio conversion successful: {len(audio_array)} samples at {sr}Hz")
            except Exception as e:
                print(f"❌ Failed to load converted audio: {e}")
                raise HTTPException(status_code=400, detail=f"Failed to load converted audio: {str(e)}")

        # Ensure we have valid audio data
        if len(audio_array) == 0:
            print("⚠️ Empty audio array, skipping processing")
            return {
                "session_id": session_id,
                "status": "skipped",
                "frame_count": session["frame_count"],
                "message": "Empty audio chunk skipped"
            }

        # Process chunk with streaming SDK
        chunksize = (3, 5, 2)  # Default chunk size for real-time
        print(f"🎬 Processing audio chunk with SDK: {len(audio_array)} samples")

        try:
            sdk.run_chunk(audio_array, chunksize)
            session["frame_count"] += 1
            print(f"✅ Successfully processed chunk {session['frame_count']}")
        except Exception as e:
            print(f"❌ SDK processing failed: {e}")
            raise HTTPException(status_code=500, detail=f"SDK processing failed: {str(e)}")

        # Clean up temporary files
        try:
            os.remove(temp_audio_path)
            if os.path.exists(wav_path):
                os.remove(wav_path)
        except:
            pass

        if is_final:
            # Close the streaming session
            print(f"🎬 Finalizing streaming session {session_id}")
            try:
                sdk.close()
                print("✅ SDK closed successfully")
            except Exception as e:
                print(f"⚠️ Error closing SDK: {e}")

            return {
                "session_id": session_id,
                "status": "completed",
                "frame_count": session["frame_count"],
                "message": "Streaming session completed"
            }
        else:
            return {
                "session_id": session_id,
                "status": "processing",
                "frame_count": session["frame_count"],
                "message": f"Processed chunk {session['frame_count']}",
                "audio_duration_ms": len(audio_array) / 16000 * 1000
            }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Unexpected error in stream_audio_chunk: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process audio chunk: {str(e)}")


@app.websocket("/ws/stream/{session_id}")
async def websocket_stream(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time streaming
    """
    await websocket.accept()

    if session_id not in streaming_sessions:
        await websocket.send_json({"error": "Session not found"})
        await websocket.close()
        return

    session = streaming_sessions[session_id]
    sdk = session["sdk"]
    debug_mode = session.get("debug_mode", False)

    try:
        print(f"🔌 WebSocket connected for session {session_id} (debug_mode: {debug_mode})")

        # Send initial connection confirmation
        await websocket.send_json({
            "type": "status",
            "message": f"WebSocket connected successfully {'(debug mode)' if debug_mode else ''}",
            "session_id": session_id,
            "debug_mode": debug_mode
        })

        while True:
            # Receive audio data from client
            data = await websocket.receive_json()
            print(f"🔌 Received WebSocket message: {data.get('type', 'unknown')}")
            print(f"🔌 Message keys: {list(data.keys())}")

            if data.get("type") == "audio_chunk":
                # Decode base64 audio data
                audio_data = base64.b64decode(data["audio_data"])
                print(f"🔌 Received audio chunk: {len(audio_data)} bytes (base64 length: {len(data['audio_data'])})")

                # Save to temporary file
                temp_audio_path = os.path.join(session["temp_dir"], f"chunk_{session['frame_count']}.webm")
                with open(temp_audio_path, "wb") as f:
                    f.write(audio_data)

                if debug_mode:
                    # Debug mode - just simulate processing
                    session["frame_count"] += 1
                    print(f"🐛 Debug mode: simulated processing chunk {session['frame_count']}")

                    # Send mock frame (just echo back the original image)
                    try:
                        image_path = session["image_path"]
                        print(f"🐛 Debug mode: trying to read image from {image_path}")
                        print(f"🐛 Debug mode: file exists? {os.path.exists(image_path)}")

                        with open(image_path, "rb") as f:
                            frame_data = base64.b64encode(f.read()).decode()

                        print(f"🐛 Debug mode: sending frame {session['frame_count']} ({len(frame_data)} bytes)")
                        await websocket.send_json({
                            "type": "frame",
                            "frame_data": frame_data,
                            "frame_count": session["frame_count"]
                        })
                        print(f"🐛 Debug mode: frame {session['frame_count']} sent successfully")

                    except Exception as e:
                        print(f"🐛 Debug mode frame error: {e}")
                        import traceback
                        traceback.print_exc()

                    # Send status update
                    await websocket.send_json({
                        "type": "status",
                        "frame_count": session["frame_count"],
                        "message": f"Debug: Processed chunk {session['frame_count']}"
                    })
                else:
                    # Normal mode - process with SDK
                    try:
                        # Skip processing if audio chunk is too small (likely incomplete)
                        if len(audio_data) < 2000:  # Increase threshold to 2KB for better reliability
                            print(f"⚠️ Skipping small audio chunk: {len(audio_data)} bytes")
                            await websocket.send_json({
                                "type": "status",
                                "frame_count": session["frame_count"],
                                "message": f"Skipped small chunk ({len(audio_data)} bytes)"
                            })
                            continue

                        # Try multiple audio conversion approaches with better error handling
                        wav_path = os.path.join(session["temp_dir"], f"chunk_{session['frame_count']}.wav")
                        audio_array = None

                        # Improved audio format detection and processing
                        audio_format = 'Unknown'
                        try:
                            with open(temp_audio_path, 'rb') as f:
                                header = f.read(32)  # Read more bytes for better detection
                                if header.startswith(b'RIFF') and b'WAVE' in header:
                                    audio_format = 'WAV'
                                elif header.startswith(b'\x1a\x45\xdf\xa3'):
                                    audio_format = 'WebM'
                                elif header.startswith(b'OggS'):
                                    audio_format = 'OGG'
                                elif header[4:8] == b'ftyp':
                                    audio_format = 'MP4'
                                else:
                                    # Try to detect by content
                                    if b'webm' in header.lower() or b'matroska' in header.lower():
                                        audio_format = 'WebM'
                                    elif b'opus' in header.lower():
                                        audio_format = 'Opus'
                        except Exception as e:
                            print(f"⚠️ Audio format detection failed: {e}")

                        print(f"🔍 Detected audio format: {audio_format}")

                        # Method 1: Try direct librosa loading first (faster for WAV)
                        if audio_format == 'WAV':
                            try:
                                audio_array, sr = librosa.load(temp_audio_path, sr=16000)
                                print(f"✅ Direct WAV loading successful: {len(audio_array)} samples at {sr}Hz")
                            except Exception as e:
                                print(f"⚠️ Direct WAV loading failed: {e}")

                        # Method 2: Enhanced FFmpeg conversion with better error handling
                        if audio_array is None:
                            print(f"🔄 Using enhanced FFmpeg conversion for {audio_format} format...")

                            # Use more robust FFmpeg command with better WebM handling
                            if audio_format == 'WebM':
                                conversion_cmd = [
                                    'ffmpeg', '-loglevel', 'quiet', '-y',
                                    '-f', 'webm',  # Force input format
                                    '-i', temp_audio_path,
                                    '-vn',  # No video
                                    '-ar', '16000',  # Sample rate
                                    '-ac', '1',      # Mono
                                    '-acodec', 'pcm_s16le',  # PCM 16-bit
                                    '-f', 'wav',
                                    wav_path
                                ]
                            else:
                                # Generic conversion for other formats
                                conversion_cmd = [
                                    'ffmpeg', '-loglevel', 'quiet', '-y',
                                    '-i', temp_audio_path,
                                    '-vn',  # No video
                                    '-ar', '16000',
                                    '-ac', '1',
                                    '-acodec', 'pcm_s16le',
                                    '-f', 'wav',
                                    wav_path
                                ]

                            print(f"🔄 Converting audio: {' '.join(conversion_cmd)}")

                            try:
                                result = subprocess.run(conversion_cmd, capture_output=True, text=True, timeout=10)

                                if result.returncode == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 44:
                                    try:
                                        audio_array, sr = librosa.load(wav_path, sr=16000)
                                        print(f"✅ Enhanced FFmpeg conversion successful: {len(audio_array)} samples at {sr}Hz")
                                    except Exception as load_error:
                                        print(f"❌ Failed to load converted audio: {load_error}")
                                else:
                                    print(f"❌ Enhanced FFmpeg conversion failed: exit code {result.returncode}")
                                    if result.stderr:
                                        print(f"❌ FFmpeg stderr: {result.stderr}")

                            except subprocess.TimeoutExpired:
                                print(f"❌ FFmpeg conversion timed out")
                            except Exception as ffmpeg_error:
                                print(f"❌ FFmpeg conversion error: {ffmpeg_error}")

                        # Method 3: Fallback to raw audio processing if FFmpeg fails
                        if audio_array is None:
                            print(f"🔄 Attempting raw audio data processing as fallback...")
                            try:
                                # Try to interpret as raw PCM data
                                if len(audio_data) % 2 == 0:
                                    raw_audio = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0

                                    if len(raw_audio) > 0:
                                        # Resample if needed (assume 48kHz original)
                                        audio_array = librosa.resample(raw_audio, orig_sr=48000, target_sr=16000)
                                        print(f"✅ Raw audio processing successful: {len(audio_array)} samples")

                            except Exception as raw_error:
                                print(f"⚠️ Raw audio processing failed: {raw_error}")

                        # Method 4: Generate dummy audio for testing if all else fails
                        if audio_array is None:
                            print(f"🔄 Generating dummy audio for testing (all conversion methods failed)...")
                            # Generate 0.5 seconds of silence at 16kHz
                            audio_array = np.zeros(8000, dtype=np.float32)
                            print(f"✅ Using dummy audio: {len(audio_array)} samples")

                        if audio_array is not None:

                            # Ensure proper audio length for TensorRT model
                            min_samples = 6480  # Expected input size for online mode
                            if len(audio_array) < min_samples:
                                # Pad audio to minimum required length
                                padding = min_samples - len(audio_array)
                                audio_array = np.pad(audio_array, (0, padding), mode='constant', constant_values=0)
                                print(f"🔧 Padded audio from {len(audio_array) - padding} to {len(audio_array)} samples")

                            # Process with SDK using proper chunk size
                            chunksize = (3, 5, 2)
                            print(f"🎬 Processing audio with SDK: {len(audio_array)} samples")

                            try:
                                # Add TensorRT error handling and recovery
                                try:
                                    sdk.run_chunk(audio_array, chunksize)
                                    session["frame_count"] += 1
                                    print(f"✅ SDK processing successful, frame count: {session['frame_count']}")
                                except Exception as trt_error:
                                    if "Runtime dimension does not satisfy" in str(trt_error):
                                        print(f"🔧 TensorRT dimension error detected, attempting recovery...")

                                        # Try to get a fresh SDK instance
                                        try:
                                            fresh_sdk = model.get_sdk()
                                            session["sdk"] = fresh_sdk

                                            # Try with minimal chunk size
                                            fresh_sdk.run_chunk(audio_array, (1, 1, 1))
                                            session["frame_count"] += 1
                                            print(f"✅ SDK recovery successful, frame count: {session['frame_count']}")
                                        except Exception as recovery_error:
                                            print(f"❌ SDK recovery failed: {recovery_error}")

                                            # Fall back to debug mode for this session
                                            session["debug_mode"] = True
                                            session["frame_count"] += 1
                                            print(f"🐛 Falling back to debug mode for session {session_id}")

                                            # Send debug frame (original image)
                                            try:
                                                image_path = session["image_path"]
                                                if os.path.exists(image_path):
                                                    with open(image_path, "rb") as f:
                                                        frame_data = base64.b64encode(f.read()).decode()

                                                    await websocket.send_json({
                                                        "type": "frame",
                                                        "frame_data": frame_data,
                                                        "frame_count": session["frame_count"],
                                                        "frame_source": "debug_fallback"
                                                    })
                                                    print(f"🐛 Sent debug fallback frame {session['frame_count']}")
                                            except Exception as debug_error:
                                                print(f"🐛 Debug fallback frame error: {debug_error}")

                                            # Continue processing in debug mode
                                            await websocket.send_json({
                                                "type": "status",
                                                "frame_count": session["frame_count"],
                                                "message": f"Debug mode: Processed chunk {session['frame_count']}"
                                            })
                                            continue
                                    else:
                                        # Re-raise non-TensorRT errors
                                        raise trt_error

                                # Wait a bit for frame to be generated
                                await asyncio.sleep(0.3)

                                # Get the latest frame - try multiple possible locations
                                # The StreamingFrameWriter uses frame_{frame_count:06d}.png format
                                frame_paths = [
                                    os.path.join(session["output_dir"], f"frame_{session['frame_count']:06d}.png"),
                                    os.path.join(session["output_dir"], f"frame_{session['frame_count']:05d}.png"),
                                    os.path.join(session["output_dir"], f"frame_{session['frame_count']:04d}.png"),
                                    os.path.join(session["output_dir"], f"frame_{session['frame_count']:03d}.png"),
                                    os.path.join(session["output_dir"], f"frame_{session['frame_count']}.png"),
                                    os.path.join(session["output_dir"], f"{session['frame_count']:06d}.png"),
                                ]

                                frame_found = False
                                frame_path = None

                                for potential_path in frame_paths:
                                    print(f"🔍 Checking for frame at: {potential_path}")

                                    # Wait a bit for frame to be written
                                    max_wait = 15  # Wait up to 1.5 seconds
                                    wait_count = 0
                                    while not os.path.exists(potential_path) and wait_count < max_wait:
                                        await asyncio.sleep(0.1)
                                        wait_count += 1

                                    if os.path.exists(potential_path):
                                        frame_path = potential_path
                                        frame_found = True
                                        break

                                if frame_found and frame_path:
                                        # Read and encode frame as base64
                                        with open(frame_path, "rb") as f:
                                            frame_data = base64.b64encode(f.read()).decode()

                                        print(f"📤 Sending generated frame {session['frame_count']} ({len(frame_data)} bytes) from {frame_path}")
                                        # Send frame to client
                                        await safe_websocket_send(websocket, {
                                            "type": "frame",
                                            "frame_data": frame_data,
                                            "frame_count": session["frame_count"],
                                            "frame_source": "generated"
                                        })
                                else:
                                    print(f"⚠️ Generated frame not found in any expected location")
                                    print(f"   Checked paths: {frame_paths}")

                                    # List files in output directory for debugging
                                    try:
                                        output_files = os.listdir(session["output_dir"])
                                        print(f"   Files in output dir: {output_files[:10]}...")  # Show first 10 files
                                    except:
                                        print(f"   Could not list files in output dir")

                                    # Send status without frame
                                    await safe_websocket_send(websocket, {
                                        "type": "status",
                                        "frame_count": session["frame_count"],
                                        "message": f"Processed chunk {session['frame_count']} (frame not ready)"
                                    })

                                # Send status update
                                await safe_websocket_send(websocket, {
                                    "type": "status",
                                    "frame_count": session["frame_count"],
                                    "message": f"Processed chunk {session['frame_count']}"
                                })

                            except Exception as sdk_error:
                                print(f"❌ SDK processing error: {sdk_error}")
                                import traceback
                                traceback.print_exc()

                                # Check if WebSocket is still open before sending
                                try:
                                    if websocket.client_state.name == 'CONNECTED':
                                        await websocket.send_json({
                                            "type": "error",
                                            "message": f"SDK processing failed: {str(sdk_error)}"
                                        })
                                except Exception as ws_error:
                                    print(f"⚠️ Could not send error message via WebSocket: {ws_error}")
                        else:
                            print(f"❌ All audio processing methods failed")
                            # Check if WebSocket is still open before sending
                            try:
                                if websocket.client_state.name == 'CONNECTED':
                                    await websocket.send_json({
                                        "type": "error",
                                        "message": f"Failed to process audio chunk"
                                    })
                            except Exception as ws_error:
                                print(f"⚠️ Could not send error message via WebSocket: {ws_error}")

                    except Exception as processing_error:
                        print(f"❌ Audio processing error: {processing_error}")
                        import traceback
                        traceback.print_exc()

                        await websocket.send_json({
                            "type": "error",
                            "message": f"Audio processing failed: {str(processing_error)}"
                        })

                # Cleanup temp files
                try:
                    os.remove(temp_audio_path)
                    if os.path.exists(wav_path):
                        os.remove(wav_path)
                except:
                    pass

            elif data.get("type") == "test_frame_request":
                print(f"🧪 Received test frame request for session {session_id}")

                # Send a test frame (just echo back the original image)
                try:
                    image_path = session["image_path"]
                    print(f"🧪 Test: reading image from {image_path}")

                    if os.path.exists(image_path):
                        with open(image_path, "rb") as f:
                            frame_data = base64.b64encode(f.read()).decode()

                        session["frame_count"] += 1
                        print(f"🧪 Test: sending frame {session['frame_count']} ({len(frame_data)} bytes)")

                        await websocket.send_json({
                            "type": "frame",
                            "frame_data": frame_data,
                            "frame_count": session["frame_count"]
                        })

                        await websocket.send_json({
                            "type": "status",
                            "frame_count": session["frame_count"],
                            "message": f"Test frame {session['frame_count']} sent successfully"
                        })

                        print(f"🧪 Test: frame {session['frame_count']} sent successfully")
                    else:
                        print(f"🧪 Test: image file not found at {image_path}")
                        await websocket.send_json({
                            "type": "error",
                            "message": "Image file not found for test frame"
                        })

                except Exception as e:
                    print(f"🧪 Test frame error: {e}")
                    import traceback
                    traceback.print_exc()
                    await websocket.send_json({
                        "type": "error",
                        "message": f"Test frame error: {str(e)}"
                    })

            elif data.get("type") == "stop":
                print(f"🔌 Received stop signal for session {session_id}")
                break

    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnected for session {session_id}")
    except Exception as e:
        print(f"❌ WebSocket error for session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        try:
            await websocket.send_json({"error": str(e)})
        except:
            pass
    finally:
        print(f"🔌 Closing WebSocket for session {session_id}")
        try:
            await websocket.close()
        except:
            pass


@app.delete("/stop_streaming/{session_id}")
async def stop_streaming_session(session_id: str):
    """
    Stop and clean up a streaming session
    """
    if session_id not in streaming_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = streaming_sessions[session_id]

    try:
        # Close SDK
        if hasattr(session["sdk"], "close"):
            session["sdk"].close()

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


@app.post("/cleanup_sessions")
async def cleanup_sessions_endpoint():
    """
    Manually trigger cleanup of old/inactive sessions
    """
    sessions_before = len(streaming_sessions)
    await cleanup_old_sessions()
    sessions_after = len(streaming_sessions)

    return {
        "status": "success",
        "sessions_before": sessions_before,
        "sessions_after": sessions_after,
        "sessions_cleaned": sessions_before - sessions_after,
        "message": f"Cleaned up {sessions_before - sessions_after} sessions"
    }


@app.get("/sessions")
async def list_sessions():
    """
    List all active streaming sessions
    """
    current_time = time.time()
    session_info = []

    for session_id, session in streaming_sessions.items():
        session_age = current_time - session["created_at"]
        session_info.append({
            "session_id": session_id,
            "created_at": session["created_at"],
            "age_seconds": round(session_age, 2),
            "frame_count": session["frame_count"]
        })

    return {
        "active_sessions": len(streaming_sessions),
        "max_sessions": MAX_CONCURRENT_SESSIONS,
        "sessions": session_info
    }


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Ditto FastAPI Server")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--data-root", default="./checkpoints/ditto_trt_Ampere_Plus", help="Path to TensorRT models")
    parser.add_argument("--cfg-pkl", default="./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl", help="Path to config pickle")
    
    args = parser.parse_args()
    
    # Set environment variables for model initialization
    os.environ["DITTO_DATA_ROOT"] = args.data_root
    os.environ["DITTO_CFG_PKL"] = args.cfg_pkl
    
    print(f"🚀 Starting Ditto FastAPI server on {args.host}:{args.port}")
    print(f"📁 Data root: {args.data_root}")
    print(f"⚙️  Config: {args.cfg_pkl}")
    
    uvicorn.run(app, host=args.host, port=args.port)
