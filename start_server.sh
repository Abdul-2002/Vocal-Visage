#!/bin/bash

# Ditto Talking Head Server Startup Script
# This script ensures the FastAPI server runs in the correct conda environment

echo "🚀 Starting Ditto Talking Head Server..."

# Check if conda is available
if ! command -v conda &> /dev/null; then
    echo "❌ Error: conda is not available"
    echo "Please install conda or ensure it's in your PATH"
    exit 1
fi

# Check if ditto environment exists
if ! conda env list | grep -q "^ditto "; then
    echo "❌ Error: 'ditto' conda environment not found"
    echo "Please create the environment first:"
    echo "  conda env create -f environment.yaml"
    exit 1
fi

# Activate the ditto environment
echo "🐍 Activating 'ditto' conda environment..."
source $(conda info --base)/etc/profile.d/conda.sh
conda activate ditto

# Verify we're in the correct environment
if [ "$CONDA_DEFAULT_ENV" != "ditto" ]; then
    echo "❌ Error: Failed to activate 'ditto' environment"
    echo "Current environment: $CONDA_DEFAULT_ENV"
    exit 1
fi

echo "✅ Successfully activated 'ditto' environment"

# Check if required checkpoints exist
if [ ! -d "./checkpoints/ditto_trt_Ampere_Plus" ]; then
    echo "❌ Error: Model checkpoints not found at ./checkpoints/ditto_trt_Ampere_Plus"
    echo "Please download the model checkpoints first"
    exit 1
fi

if [ ! -f "./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl" ]; then
    echo "❌ Error: Config file not found at ./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl"
    echo "Please download the model checkpoints first"
    exit 1
fi

echo "✅ Model checkpoints found"

# Check CUDA availability
python -c "import torch; print(f'🚀 CUDA available: {torch.cuda.is_available()}'); print(f'🚀 CUDA device: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"None\"}')"

# Install FastAPI requirements if not already installed
echo "📦 Checking FastAPI requirements..."
# Attempt to install python-form-data explicitly first
pip install python-form-data>=0.0.3 || echo "⚠️ Warning: Failed to install python-form-data explicitly. Proceeding with requirements_api.txt."
pip install -r requirements_api.txt

# Set environment variables for model paths
export DITTO_DATA_ROOT="./checkpoints/ditto_trt_Ampere_Plus"
export DITTO_CFG_PKL="./checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl"

# Start the FastAPI server
echo "🚀 Starting FastAPI server..."
echo "📁 Data root: $DITTO_DATA_ROOT"
echo "⚙️  Config: $DITTO_CFG_PKL"
echo "🌐 Server will be available at: http://localhost:8001"
echo "📚 API docs at: http://localhost:8001/docs"
echo ""
echo "Press Ctrl+C to stop the server"

# Run the server with proper error handling
python fastapi_server.py --host 0.0.0.0 --port 8001
