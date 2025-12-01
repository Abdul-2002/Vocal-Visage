#!/usr/bin/env python3
"""
Test script for the new TTS batch lip sync endpoint
This tests the reliable batch processing approach that bypasses real-time streaming issues
"""

import requests
import os
import time

def test_tts_batch_lipsync():
    """Test the new TTS batch lip sync endpoint"""
    
    # API endpoint
    url = "http://localhost:8000/api/tts_batch_lipsync"
    
    # Test data
    text = "Hello, this is a test of the new TTS batch lip sync functionality."
    voice_name = "en-IN-AartiNeural"
    
    # Use a test image (you can replace this with any image file)
    image_path = "test_image.jpg"  # You'll need to provide this
    
    # Check if test image exists
    if not os.path.exists(image_path):
        print(f"❌ Test image not found: {image_path}")
        print("Please provide a test image file or use the web interface")
        return False
    
    try:
        print(f"🧪 Testing TTS batch lip sync endpoint...")
        print(f"📝 Text: {text}")
        print(f"🔊 Voice: {voice_name}")
        print(f"🖼️ Image: {image_path}")
        
        # Prepare form data
        with open(image_path, 'rb') as img_file:
            files = {
                'image': ('test_image.jpg', img_file, 'image/jpeg')
            }
            data = {
                'text': text,
                'voice_name': voice_name
            }
            
            print(f"🚀 Sending request to {url}...")
            start_time = time.time()
            
            response = requests.post(url, files=files, data=data, timeout=120)
            
            end_time = time.time()
            processing_time = end_time - start_time
            
            print(f"⏱️ Processing time: {processing_time:.2f} seconds")
            
            if response.status_code == 200:
                print(f"✅ Success! Response size: {len(response.content)} bytes")
                
                # Save the result video
                output_path = f"test_output_{int(time.time())}.mp4"
                with open(output_path, 'wb') as f:
                    f.write(response.content)
                
                print(f"💾 Video saved to: {output_path}")
                return True
            else:
                print(f"❌ Error: {response.status_code}")
                print(f"❌ Response: {response.text}")
                return False
                
    except requests.exceptions.Timeout:
        print(f"❌ Request timed out")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_server_health():
    """Test if the server is running and healthy"""
    try:
        response = requests.get("http://localhost:8000/health", timeout=5)
        if response.status_code == 200:
            print(f"✅ Server is healthy")
            return True
        else:
            print(f"⚠️ Server responded with status: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Server health check failed: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Testing TTS Batch Lip Sync Endpoint")
    print("=" * 50)
    
    # Test server health first
    if not test_server_health():
        print("❌ Server is not healthy, aborting tests")
        exit(1)
    
    # Test the new endpoint
    success = test_tts_batch_lipsync()
    
    if success:
        print("\n✅ All tests passed!")
    else:
        print("\n❌ Tests failed!")
        print("💡 Try using the web interface at http://localhost:3001")
