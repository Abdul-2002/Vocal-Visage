#!/usr/bin/env python3
"""
Test script for Ditto FastAPI server
Tests the API with specified audio and image files and measures processing time
"""

import requests
import time
import os
import sys
from pathlib import Path
import argparse


def test_api_health(base_url: str):
    """Test if the API is running and healthy"""
    try:
        response = requests.get(f"{base_url}/health", timeout=10)
        if response.status_code == 200:
            health_data = response.json()
            print("🟢 API Health Check:")
            print(f"   Status: {health_data.get('status', 'unknown')}")
            print(f"   Model Initialized: {health_data.get('model_initialized', False)}")
            print(f"   CUDA Available: {health_data.get('torch_cuda_available', False)}")
            if health_data.get('cuda_device'):
                print(f"   CUDA Device: {health_data.get('cuda_device')}")
            return health_data.get('model_initialized', False)
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ Cannot connect to API: {e}")
        return False


def test_generate_video(base_url: str, audio_path: str, image_path: str, output_path: str = None):
    """Test the video generation endpoint"""
    
    # Check if files exist
    if not os.path.exists(audio_path):
        print(f"❌ Audio file not found: {audio_path}")
        return False
    
    if not os.path.exists(image_path):
        print(f"❌ Image file not found: {image_path}")
        return False
    
    print(f"🎬 Testing video generation...")
    print(f"   Audio: {audio_path}")
    print(f"   Image: {image_path}")
    
    # Prepare files for upload
    files = {
        'image': ('image.png', open(image_path, 'rb'), 'image/png'),
        'audio': ('audio.wav', open(audio_path, 'rb'), 'audio/wav')
    }
    
    # Optional output filename
    data = {}
    if output_path:
        output_filename = os.path.basename(output_path).replace('.mp4', '')
        data['output_filename'] = output_filename
    
    try:
        print("⏳ Sending request to API...")
        start_time = time.time()
        
        # Make the API request
        response = requests.post(
            f"{base_url}/generate",
            files=files,
            data=data,
            timeout=300  # 5 minutes timeout
        )
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Close file handles
        files['image'][1].close()
        files['audio'][1].close()
        
        if response.status_code == 200:
            # Save the generated video
            if not output_path:
                output_path = f"api_test_result_{int(time.time())}.mp4"
            
            with open(output_path, 'wb') as f:
                f.write(response.content)
            
            file_size = os.path.getsize(output_path)
            
            print("✅ Video generation successful!")
            print(f"   ⏱️  Processing Time: {processing_time:.2f} seconds")
            print(f"   📁 Output File: {output_path}")
            print(f"   📊 File Size: {file_size / (1024*1024):.2f} MB")
            print(f"   🎯 Average Speed: {file_size / processing_time / 1024:.2f} KB/s")
            
            return True, processing_time, output_path
            
        else:
            print(f"❌ API request failed: {response.status_code}")
            print(f"   Error: {response.text}")
            return False, processing_time, None
            
    except requests.exceptions.Timeout:
        print("❌ Request timed out (>5 minutes)")
        return False, None, None
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return False, None, None
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False, None, None


def get_audio_duration(audio_path: str):
    """Get audio duration using librosa if available, otherwise estimate"""
    try:
        import librosa
        audio, sr = librosa.load(audio_path, sr=None)
        duration = len(audio) / sr
        return duration
    except ImportError:
        # Fallback: estimate based on file size (rough approximation)
        file_size = os.path.getsize(audio_path)
        # Rough estimate: 16kHz, 16-bit mono WAV ≈ 32KB per second
        estimated_duration = file_size / 32000
        return estimated_duration
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(description="Test Ditto FastAPI server")
    parser.add_argument("--url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--audio", default="9a0a3144-b6d2-4bc9-9062-41f41e957b84.wav", help="Audio file path")
    parser.add_argument("--image", default="image.png", help="Image file path")
    parser.add_argument("--output", help="Output video path (optional)")
    parser.add_argument("--no-health-check", action="store_true", help="Skip health check")
    
    args = parser.parse_args()
    
    print("🚀 Ditto API Test Script")
    print("=" * 50)
    
    # Health check
    if not args.no_health_check:
        print("1️⃣ Checking API health...")
        if not test_api_health(args.url):
            print("❌ API is not ready. Make sure the server is running and the model is loaded.")
            sys.exit(1)
        print()
    
    # Get audio duration for performance metrics
    audio_duration = get_audio_duration(args.audio)
    if audio_duration:
        print(f"🎵 Audio Duration: {audio_duration:.2f} seconds")
        print()
    
    # Test video generation
    print("2️⃣ Testing video generation...")
    success, processing_time, output_file = test_generate_video(
        args.url, args.audio, args.image, args.output
    )
    
    if success and processing_time and audio_duration:
        print()
        print("📊 Performance Metrics:")
        print(f"   Real-time Factor: {processing_time / audio_duration:.2f}x")
        if processing_time < audio_duration:
            print("   🚀 Faster than real-time!")
        else:
            print("   🐌 Slower than real-time")
        
        print()
        print("🎉 Test completed successfully!")
        if output_file:
            print(f"   You can now play the generated video: {output_file}")
    elif success:
        print("🎉 Test completed successfully!")
    else:
        print("❌ Test failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
