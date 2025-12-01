# Vocal-Visage: Ditto Talking Head Synthesis System

<div align="center">

**A complete real-time talking head synthesis system using Ditto motion-space diffusion model**

[![Paper](https://img.shields.io/badge/Paper-arXiv-red)](https://arxiv.org/abs/2411.19509)
[![Model](https://img.shields.io/badge/Model-HuggingFace-yellow)](https://huggingface.co/digital-avatar/ditto-talkinghead)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue)](LICENSE)

</div>

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Frontend](#frontend)
- [Docker Deployment](#docker-deployment)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Citation](#citation)
- [License](#license)

## 🎯 Overview

Vocal-Visage is a complete implementation of the Ditto talking head synthesis system, providing:

- **Real-time lip synchronization** from audio to video
- **RESTful API** for easy integration
- **Web frontend** for interactive usage
- **Batch processing** for offline generation
- **Streaming support** for live applications

The system uses the Ditto motion-space diffusion model for controllable real-time talking head synthesis, optimized with TensorRT for fast inference.

## ✨ Features

### Core Capabilities
- 🎬 **Talking Head Generation**: Create realistic talking head videos from images and audio
- ⚡ **Real-time Processing**: Optimized with TensorRT for fast inference
- 🌐 **REST API**: FastAPI-based server with comprehensive endpoints
- 💬 **Chat Integration**: Built-in support for Azure Chat and TTS services
- 📱 **Web Interface**: React-based frontend for easy interaction
- 🔄 **Streaming Support**: WebSocket-based real-time streaming
- 🐳 **Docker Ready**: Complete containerization support

### Technical Features
- **TensorRT Optimization**: Pre-compiled models for NVIDIA GPUs (Ampere+)
- **ONNX Support**: Flexible model format for different hardware
- **Multi-modal Input**: Support for images, videos, and audio
- **Batch Processing**: Efficient offline video generation
- **Session Management**: Concurrent session handling with resource management

## 🏗️ Architecture

```
┌─────────────────┐
│   React Frontend │
│   (Port 3000)    │
└────────┬─────────┘
         │
         ▼
┌─────────────────┐     ┌──────────────────┐
│  FastAPI Server │────▶│  Azure Chat/TTS  │
│   (Port 8000)   │     │   (External)     │
└────────┬────────┘     └──────────────────┘
         │
         ▼
┌─────────────────┐
│  Ditto Pipeline │
│  - Audio2Motion │
│  - MotionStitch │
│  - Warp/Decode  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  TensorRT Models│
│  (GPU Inference)│
└─────────────────┘
```

### Components

1. **Core Pipeline** (`core/`)
   - `atomic_components/`: Individual processing components
   - `models/`: Neural network models
   - `aux_models/`: Supporting models (face detection, landmarks)
   - `utils/`: Utility functions

2. **API Server** (`fastapi_server.py`)
   - REST endpoints for video generation
   - WebSocket support for streaming
   - Session management
   - Azure service integration

3. **Frontend** (`fr/`)
   - React-based web interface
   - Real-time video display
   - Chat interface integration

4. **Inference Scripts**
   - `inference.py`: Batch processing
   - `stream_pipeline_online.py`: Real-time streaming
   - `stream_pipeline_offline.py`: Offline processing

## 🚀 Installation

### Prerequisites

- **OS**: Linux (tested on CentOS 7.2, Ubuntu 20.04+)
- **GPU**: NVIDIA GPU with CUDA support (8GB+ VRAM recommended)
- **CUDA**: 12.1+
- **Python**: 3.10
- **TensorRT**: 8.6.1

### Step 1: Clone Repository

```bash
git clone <repository-url>
cd Vocal-Visage
```

### Step 2: Install Git LFS

```bash
# Install Git LFS
git lfs install

# Pull large files (checkpoints, models)
git lfs pull
```

### Step 3: Set Up Conda Environment

```bash
# Create conda environment
conda env create -f environment.yaml

# Activate environment
conda activate ditto
```

### Step 4: Install Additional Dependencies

```bash
# Install FastAPI dependencies
pip install -r requirements_api.txt

# Install frontend dependencies (if using frontend)
cd fr
npm install
cd ..
```

### Step 5: Download Checkpoints

The checkpoints should be automatically pulled with Git LFS. If not, download from HuggingFace:

```bash
git lfs install
git clone https://huggingface.co/digital-avatar/ditto-talkinghead checkpoints
```

Expected checkpoint structure:
```
checkpoints/
├── ditto_cfg/
│   ├── v0.4_hubert_cfg_trt.pkl
│   └── v0.4_hubert_cfg_trt_online.pkl
├── ditto_onnx/
│   ├── appearance_extractor.onnx
│   ├── decoder.onnx
│   ├── hubert.onnx
│   └── ... (other ONNX models)
└── ditto_trt_Ampere_Plus/
    ├── appearance_extractor_fp16.engine
    ├── decoder_fp16.engine
    └── ... (other TensorRT engines)
```

## 🎬 Quick Start

### 1. Start the API Server

```bash
# Using startup script (recommended)
./start_server.sh

# Or manually
conda activate ditto
python fastapi_server.py --host 0.0.0.0 --port 8000
```

The server will be available at:
- **API**: http://localhost:8000
- **Interactive Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### 2. Start the Frontend (Optional)

```bash
cd fr
npm start
```

Frontend will be available at: http://localhost:3000

### 3. Test the System

```bash
# Test API
python test_api.py \
    --audio "./example/audio.wav" \
    --image "./example/image.png" \
    --output "result.mp4"

# Or use the simple test script
python run_test.py
```

## 📖 Usage

### Command Line Inference

```bash
python inference.py \
    --data_root "./checkpoints/ditto_trt_Ampere_Plus" \
    --cfg_pkl "./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl" \
    --audio_path "./example/audio.wav" \
    --source_path "./example/image.png" \
    --output_path "./result.mp4"
```

### API Usage

#### Generate Video

```bash
curl -X POST "http://localhost:8000/generate" \
     -F "image=@image.png" \
     -F "audio=@audio.wav" \
     -o result.mp4
```

#### Python Client

```python
import requests

# Health check
response = requests.get("http://localhost:8000/health")
print(response.json())

# Generate video
files = {
    'image': open('image.png', 'rb'),
    'audio': open('audio.wav', 'rb')
}
response = requests.post("http://localhost:8000/generate", files=files)

with open('result.mp4', 'wb') as f:
    f.write(response.content)
```

#### TTS with Lip Sync (Batch)

```python
import requests

files = {
    'text': 'Hello, this is a test message.',
    'voice_name': 'en-IN-AaritNeural',
    'image': open('image.png', 'rb')
}

response = requests.post(
    "http://localhost:8000/api/tts_batch_lipsync",
    files=files
)

with open('result.mp4', 'wb') as f:
    f.write(response.content)
```

### Real-time Streaming

#### Start Streaming Session

```bash
curl -X POST "http://localhost:8000/start_streaming" \
     -F "image=@image.png"
```

Response:
```json
{
  "session_id": "abc12345",
  "status": "ready"
}
```

#### Stream Audio Chunks

```bash
curl -X POST "http://localhost:8000/stream_audio" \
     -F "session_id=abc12345" \
     -F "audio_chunk=@chunk.webm" \
     -F "is_final=false"
```

#### WebSocket Streaming

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/stream/abc12345');

ws.onopen = () => {
  // Send audio chunks
  ws.send(JSON.stringify({
    type: 'audio_chunk',
    audio_data: base64AudioData
  }));
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === 'frame') {
    // Display frame
    displayFrame(data.frame_data);
  }
};
```

## 📚 API Documentation

### Endpoints

#### Health & Status
- `GET /` - Root endpoint
- `GET /health` - Health check with model status
- `GET /sessions` - List active streaming sessions

#### Video Generation
- `POST /generate` - Generate talking head video (batch)
- `POST /api/tts_batch_lipsync` - TTS + lip sync in one call

#### Streaming
- `POST /start_streaming` - Start a streaming session
- `POST /stream_audio` - Process audio chunk
- `DELETE /stop_streaming/{session_id}` - Stop session
- `WebSocket /ws/stream/{session_id}` - Real-time streaming

#### Azure Integration (Proxy)
- `POST /api/chat` - Chat API proxy
- `POST /api/text_to_speech` - TTS API proxy

### Request/Response Examples

See [API_README.md](API_README.md) for detailed API documentation.

## 🎨 Frontend

The React frontend provides a complete user interface for:
- Image upload
- Chat interaction
- Real-time video display
- Performance monitoring

### Setup

```bash
cd fr
npm install
npm start
```

### Configuration

Update API endpoints in `fr/src/App.js`:
```javascript
const API_BASE = 'http://localhost:8000';
const AZURE_API_BASE = 'https://your-azure-endpoint.com';
```

See [FRONTEND_SETUP.md](FRONTEND_SETUP.md) for detailed frontend documentation.

## 🐳 Docker Deployment

### Build Image

```bash
docker build -t ditto-talkinghead-api:latest .
```

### Run Container

```bash
docker run -d \
    --name ditto-api \
    --gpus all \
    -p 8000:8000 \
    -v $(pwd)/tmp:/app/tmp \
    --restart unless-stopped \
    ditto-talkinghead-api:latest
```

See [DOCKER_README.md](DOCKER_README.md) for detailed Docker documentation.

## 📁 Project Structure

```
Vocal-Visage/
├── core/                          # Core pipeline components
│   ├── atomic_components/         # Individual processing components
│   │   ├── audio2motion.py        # Audio to motion conversion
│   │   ├── avatar_registrar.py    # Avatar registration
│   │   ├── decode_f3d.py          # 3D decoding
│   │   ├── motion_stitch.py       # Motion stitching
│   │   ├── warp_f3d.py            # 3D warping
│   │   └── ...
│   ├── models/                    # Neural network models
│   │   ├── appearance_extractor.py
│   │   ├── decoder.py
│   │   ├── motion_extractor.py
│   │   └── ...
│   ├── aux_models/                # Supporting models
│   │   ├── blaze_face.py
│   │   ├── face_mesh.py
│   │   ├── hubert_stream.py
│   │   └── ...
│   └── utils/                     # Utility functions
├── checkpoints/                   # Model checkpoints (Git LFS)
│   ├── ditto_cfg/                 # Configuration files
│   ├── ditto_onnx/                # ONNX models
│   └── ditto_trt_Ampere_Plus/     # TensorRT engines
├── fr/                            # React frontend
│   ├── src/                       # Source code
│   ├── public/                    # Public assets
│   └── package.json
├── example/                       # Example files
├── scripts/                        # Utility scripts
│   └── cvt_onnx_to_trt.py        # ONNX to TensorRT converter
├── fastapi_server.py              # Main API server
├── inference.py                    # Batch inference script
├── stream_pipeline_online.py      # Online streaming pipeline
├── stream_pipeline_offline.py     # Offline streaming pipeline
├── environment.yaml               # Conda environment
├── requirements_api.txt            # Python API dependencies
├── start_server.sh                # Server startup script
├── start_frontend.sh              # Frontend startup script
└── README.md                       # This file
```

## 🔧 Troubleshooting

### Model Loading Issues

**Problem**: Model not loading or CUDA errors

**Solutions**:
- Verify checkpoints are downloaded: `ls checkpoints/ditto_trt_Ampere_Plus/`
- Check CUDA availability: `python -c "import torch; print(torch.cuda.is_available())"`
- Ensure sufficient GPU memory: `nvidia-smi`
- Verify TensorRT installation: `python -c "import tensorrt"`

### GPU Memory Issues

**Problem**: Out of memory errors

**Solutions**:
- Reduce concurrent sessions: Modify `MAX_CONCURRENT_SESSIONS` in `fastapi_server.py`
- Use smaller batch sizes
- Close inactive sessions: `POST /cleanup_sessions`
- Monitor GPU usage: `watch -n 1 nvidia-smi`

### Audio Processing Issues

**Problem**: Audio conversion failures

**Solutions**:
- Ensure FFmpeg is installed: `ffmpeg -version`
- Check audio format compatibility (WAV preferred)
- Verify audio sample rate (16kHz expected)
- Check file permissions

### API Connection Issues

**Problem**: CORS errors or connection refused

**Solutions**:
- Verify server is running: `curl http://localhost:8000/health`
- Check firewall settings
- Verify CORS configuration in `fastapi_server.py`
- Check port availability: `netstat -tuln | grep 8000`

### Frontend Issues

**Problem**: Frontend not connecting to API

**Solutions**:
- Verify API_BASE URL in `fr/src/App.js`
- Check browser console for errors
- Ensure CORS is enabled on backend
- Verify network connectivity

### Git LFS Issues

**Problem**: Large files not downloading

**Solutions**:
```bash
# Reinstall Git LFS
git lfs install

# Pull LFS files explicitly
git lfs pull

# Check LFS status
git lfs ls-files
```

## 🎓 Citation

If you use this codebase in your research, please cite:

```bibtex
@article{li2024ditto,
    title={Ditto: Motion-Space Diffusion for Controllable Realtime Talking Head Synthesis},
    author={Li, Tianqi and Zheng, Ruobing and Yang, Minghui and Chen, Jingdong and Yang, Ming},
    journal={arXiv preprint arXiv:2411.19509},
    year={2024}
}
```

## 📄 License

This project is licensed under the Apache-2.0 License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Ditto Paper**: [arXiv:2411.19509](https://arxiv.org/abs/2411.19509)
- **Original Implementation**: [ditto-talkinghead](https://github.com/antgroup/ditto-talkinghead)
- **Model Checkpoints**: [HuggingFace](https://huggingface.co/digital-avatar/ditto-talkinghead)
- **Based on**: [S2G-MDDiffusion](https://github.com/thuhcsi/S2G-MDDiffusion) and [LivePortrait](https://github.com/KwaiVGI/LivePortrait)

## 📞 Support

For issues and questions:
1. Check the [Troubleshooting](#troubleshooting) section
2. Review API documentation at `/docs` endpoint
3. Check existing issues in the repository
4. Create a new issue with detailed information

## 🔄 Updates

- **[2025.01.21]** Updated Colab demo available
- **[2025.01.10]** Released inference codes and models
- **[2024.11.29]** Paper published on arXiv

---

**Note**: This is a research implementation. For production use, consider additional optimizations, security measures, and error handling.
