# Ditto Talking Head API - Docker Deployment

This Docker setup provides a complete containerized environment for the Ditto Talking Head FastAPI server with all dependencies, CUDA support, and model checkpoints.

## 🚀 Quick Start

### Prerequisites
- Docker with GPU support (nvidia-docker2)
- NVIDIA GPU with CUDA support
- At least 8GB GPU memory recommended

### Build and Run
```bash
# Build the image
docker build -t ditto-talkinghead-api:latest .

# Run the container
docker run -d \
    --name ditto-api \
    --gpus all \
    -p 8000:8000 \
    -v $(pwd)/tmp:/app/tmp \
    --restart unless-stopped \
    ditto-talkinghead-api:latest
```

## 📋 What's Included

### Base Image
- **NVIDIA CUDA 12.1 Runtime** on Ubuntu 22.04
- **Python 3.10** with all required packages
- **FFmpeg** for video processing
- **Git LFS** for model downloads

### Dependencies
- **PyTorch 2.5.1** with CUDA 12.1 support
- **TensorRT 8.6.1** for optimized inference
- **FastAPI** with all required packages
- **Audio/Video libraries**: librosa, opencv, imageio, ffmpeg
- **Scientific computing**: numpy, scipy, scikit-learn, scikit-image

### Model Setup
- Automatically downloads Ditto model checkpoints from HuggingFace
- TensorRT optimized models for fast inference
- Configuration files included

## 🔧 Configuration

### Environment Variables
- `CUDA_VISIBLE_DEVICES=0` - GPU device selection
- `DITTO_DATA_ROOT=/app/checkpoints/ditto_trt_Ampere_Plus` - Model path
- `DITTO_CFG_PKL=/app/checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl` - Config path

### Ports
- **8000** - FastAPI server port

### Volumes
- `/app/tmp` - Output directory for generated videos

## 📊 Usage

### Health Check
```bash
curl http://localhost:8000/health
```

### Generate Video
```bash
curl -X POST "http://localhost:8000/generate" \
     -F "image=@your_image.png" \
     -F "audio=@your_audio.wav" \
     -o result.mp4
```

### API Documentation
Visit http://localhost:8000/docs for interactive API documentation.

## 🛠️ Management Commands

### View Logs
```bash
docker logs -f ditto-api
```

### Stop Container
```bash
docker stop ditto-api
```

### Remove Container
```bash
docker rm ditto-api
```

### Remove Image
```bash
docker rmi ditto-talkinghead-api:latest
```

### Enter Container Shell
```bash
docker exec -it ditto-api bash
```

## 🔍 Troubleshooting

### GPU Not Detected
- Ensure nvidia-docker2 is installed
- Check GPU availability: `nvidia-smi`
- Verify Docker GPU support: `docker run --rm --gpus all nvidia/cuda:12.1-base-ubuntu22.04 nvidia-smi`

### Model Loading Issues
- Check container logs: `docker logs ditto-api`
- Ensure sufficient GPU memory (8GB+ recommended)
- Wait for model loading to complete (~30-60 seconds)

### Network Issues
- Check if port 8000 is available
- Verify firewall settings
- Test with: `curl http://localhost:8000/health`

## 📈 Performance

### Expected Performance
- **Model Loading**: ~30-60 seconds (one-time at startup)
- **Inference Time**: ~3-5 seconds per request
- **Memory Usage**: ~4-6GB GPU memory
- **Real-time Factor**: ~3-4x (depends on audio length)

### Optimization Tips
- Use SSD storage for faster model loading
- Ensure adequate GPU memory
- Consider multiple container instances for scaling

## 🔒 Security Notes

- Container runs as root (required for GPU access)
- No authentication implemented (add reverse proxy if needed)
- Temporary files are cleaned up automatically
- Consider network isolation for production use

## 📦 Image Details

- **Base Image**: nvidia/cuda:12.1-runtime-ubuntu22.04
- **Image Size**: ~8-10GB (includes all models and dependencies)
- **Build Time**: ~15-30 minutes (depending on network speed)
- **Runtime Requirements**: NVIDIA GPU with CUDA 12.1+ support
