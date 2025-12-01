# Ditto Talking Head FastAPI Server

This FastAPI server provides a REST API for the Ditto talking head synthesis model. The model is loaded once at startup for fast inference.

## Features

- 🚀 **Fast inference**: Model loaded at startup, no loading time per request
- 🌐 **REST API**: Simple HTTP endpoints for video generation
- 📁 **File upload**: Support for image and audio file uploads
- ⚡ **Async processing**: Non-blocking request handling
- 📊 **Performance metrics**: Built-in timing and health checks
- 🔧 **CORS enabled**: Ready for web frontend integration

## Quick Start

### 1. Start the Server

```bash
# Method 1: Using the start script (recommended)
./start_server.sh

# Method 2: Manual activation
source /home/askgalore/miniconda3/etc/profile.d/conda.sh
conda activate ditto
python fastapi_server.py --host 0.0.0.0 --port 8000
```

### 2. Test the API

```bash
# Method 1: Using the test script
python run_test.py

# Method 2: Manual test with specific files
source /home/askgalore/miniconda3/etc/profile.d/conda.sh
conda activate ditto
python test_api.py \
    --audio "./example/9a0a3144-b6d2-4bc9-9062-41f41e957b84.wav" \
    --image "./example/image.png" \
    --output "my_result.mp4"
```

## API Endpoints

### Health Check
```
GET /health
```
Returns server status and model initialization state.

### Generate Video
```
POST /generate
```
**Parameters:**
- `image`: Image file (PNG, JPG, etc.)
- `audio`: Audio file (WAV format preferred)
- `output_filename`: Optional custom filename

**Response:** Generated MP4 video file

## Example Usage

### Python Client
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

### cURL
```bash
# Health check
curl http://localhost:8000/health

# Generate video
curl -X POST "http://localhost:8000/generate" \
     -F "image=@image.png" \
     -F "audio=@audio.wav" \
     -o result.mp4
```

## Performance

The API is optimized for fast inference:
- **Model loading**: ~2-5 seconds (one-time at startup)
- **Inference time**: Typically faster than real-time
- **Memory usage**: ~4-6GB GPU memory for TensorRT models

## Configuration

Environment variables:
- `DITTO_DATA_ROOT`: Path to TensorRT models (default: `./checkpoints/ditto_trt_Ampere_Plus`)
- `DITTO_CFG_PKL`: Path to config file (default: `./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl`)

Command line options:
```bash
python fastapi_server.py --help
```

## Files

- `fastapi_server.py`: Main FastAPI server
- `test_api.py`: API testing script with performance metrics
- `start_server.sh`: Server startup script
- `run_test.py`: Simple test runner
- `requirements_api.txt`: Additional API dependencies

## Troubleshooting

### Model Not Loading
- Ensure checkpoints are downloaded: `git lfs pull`
- Check paths in environment variables
- Verify CUDA/TensorRT installation

### Import Errors
- Activate conda environment: `conda activate ditto`
- Install missing packages: `pip install fastapi uvicorn python-multipart`

### Performance Issues
- Check GPU memory usage: `nvidia-smi`
- Ensure TensorRT models are being used
- Monitor CPU/GPU utilization during inference

## API Documentation

Once the server is running, visit:
- **Interactive docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
