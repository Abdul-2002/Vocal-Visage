#!/usr/bin/env python3
"""
Simple test runner that activates the conda environment and runs the API test
"""

import subprocess
import sys
import os
import time


def run_test():
    """Run the API test with proper environment activation"""
    
    # Check if test files exist
    audio_file = "./example/9a0a3144-b6d2-4bc9-9062-41f41e957b84.wav"
    image_file = "./example/image.png"
    
    if not os.path.exists(audio_file):
        print(f"❌ Audio file not found: {audio_file}")
        return False
    
    if not os.path.exists(image_file):
        print(f"❌ Image file not found: {image_file}")
        return False
    
    print("🧪 Running Ditto API Test")
    print("=" * 50)
    
    # Prepare the command with conda environment activation
    cmd = [
        "bash", "-c",
        f"""
        source /home/askgalore/miniconda3/etc/profile.d/conda.sh && \
        conda activate ditto && \
        python test_api.py \
            --audio "{audio_file}" \
            --image "{image_file}" \
            --output "test_result.mp4"
        """
    ]
    
    try:
        # Run the test
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        
        print("STDOUT:")
        print(result.stdout)
        
        if result.stderr:
            print("STDERR:")
            print(result.stderr)
        
        if result.returncode == 0:
            print("✅ Test completed successfully!")
            return True
        else:
            print(f"❌ Test failed with return code: {result.returncode}")
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ Test timed out (>10 minutes)")
        return False
    except Exception as e:
        print(f"❌ Error running test: {e}")
        return False


if __name__ == "__main__":
    success = run_test()
    sys.exit(0 if success else 1)
