import subprocess
import os
from pathlib import Path
import sys

def main():
    print("Testing python compress functions...")
    test_dir = Path(__file__).parent
    
    video_path = test_dir / "test_video.mp4"
    image_path = test_dir / "test_image.jpg"
    
    src_dir = test_dir.parent / "src"
    compress_script = src_dir / "compress.py"
    
    if not video_path.exists() or not image_path.exists():
        print("Test files not found. Please ensure test_video.mp4 and test_image.jpg exist in the tests directory.")
        return

    print(f"\n--- Testing Video Compression ---")
    cmd_video = [sys.executable, str(compress_script), "--level", "3", str(video_path)]
    print(f"Running: {' '.join(cmd_video)}")
    try:
        subprocess.run(cmd_video, check=True)
        print("Video compression successful!")
    except subprocess.CalledProcessError as e:
        print(f"Video compression failed: {e}")

    print(f"\n--- Testing Image Compression ---")
    cmd_image = [sys.executable, str(compress_script), str(image_path)]
    print(f"Running: {' '.join(cmd_image)}")
    try:
        subprocess.run(cmd_image, check=True)
        print("Image compression successful!")
    except subprocess.CalledProcessError as e:
        print(f"Image compression failed: {e}")

if __name__ == '__main__':
    main()
