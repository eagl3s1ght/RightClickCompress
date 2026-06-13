import logging
import os
import argparse
import subprocess
from pathlib import Path
import json


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )


def check_ffmpeg():
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
        return True
    except (subprocess.SubprocessError, FileNotFoundError):
        logging.error(
            "FFmpeg not found. Please install FFmpeg to compress video files.")
        # Let's actually check the path for ffmpeg.exe
        # I probably don't have an env var, I'll need to iterate
        # over the PATH variable
        pathsChecked = 0
        for path in os.environ['PATH'].split(os.pathsep):
            ffmpeg_path = Path(path) / 'ffmpeg.exe'
            pathsChecked += 1
            if ffmpeg_path.exists():
                logging.info(f"Found FFmpeg at: {ffmpeg_path}")
                return True

        print(
            f"Checked all {pathsChecked} available path strings and couldn't find ffmpeg.exe")
        return False


def setup_pillow():
    try:
        from PIL import Image
        return Image
    except ImportError:
        logging.info("Installing Pillow...")
        try:
            subprocess.run(['pip', 'install', 'Pillow'], check=True)
            from PIL import Image
            return Image
        except subprocess.CalledProcessError as e:
            logging.error(f"Failed to install Pillow: {e}")
            return None


def get_video_bitrate(file_path: Path):
    try:
        cmd = [
            'ffprobe', '-v', 'quiet', '-select_streams', 'v:0',
            '-show_entries', 'format=bit_rate,duration', '-of', 'json', str(file_path)
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        fmt = data.get('format', {})
        bit_rate = fmt.get('bit_rate')
        if bit_rate:
            return int(float(bit_rate))
        
        # Fallback
        duration = float(fmt.get('duration', 0))
        if duration > 0:
            file_size = file_path.stat().st_size
            return int(file_size * 8 / duration)
    except Exception as e:
        logging.error(f"Error getting video info: {e}")
    return 1000000 # default to 1Mbps if everything fails


def compress_file(file_path: Path, compression_level: int = 3):
    if not file_path.exists():
        logging.error(f"File not found: {file_path}")
        return False

    file_ext = file_path.suffix.lower()[1:]
    output_path = file_path.parent / \
        f"{file_path.stem}_compressed{file_path.suffix}"

    if file_ext in ['jpg', 'jpeg', 'png']:
        Image = setup_pillow()
        if not Image:
            return False

        try:
            with Image.open(file_path) as img:
                if file_ext == 'png' and img.mode == 'RGBA':
                    img = img.convert('RGBA', colors=256)
                elif file_ext == 'png':
                    img = img.convert('RGB', colors=256)

                save_kwargs = {
                    'optimize': True,
                    'quality': 60 if file_ext in ['jpg', 'jpeg'] else None
                }
                img.save(
                    output_path, **{k: v for k, v in save_kwargs.items() if v is not None})
                logging.info(f"Image compressed successfully: {output_path}")
                return True

        except Exception as e:
            logging.error(f"Error compressing image: {e}")
            return False

    elif file_ext in ['mp4', 'mov', 'wav', 'avi', 'webp']:
        if not check_ffmpeg():
            return False

        output_path = file_path.parent / f"{file_path.stem}_compressed.mp4"
        
        compression_factors = {1: 0.9, 2: 0.8, 3: 0.7, 4: 0.6, 5: 0.5}
        factor = compression_factors.get(compression_level, 0.7)
        original_bitrate = get_video_bitrate(file_path)
        
        minimum_bitrate = 800000
        if original_bitrate > 1500000:
            target_bitrate = max(minimum_bitrate, int(original_bitrate * factor))
        else:
            target_bitrate = original_bitrate

        ffmpeg_command = [
            'ffmpeg',
            '-i', str(file_path),
            '-c:v', 'libx264',
            '-preset', 'slow',
            '-b:v', str(target_bitrate),
            '-maxrate', str(int(target_bitrate * 1.5)),
            '-bufsize', str(int(target_bitrate * 2)),
            '-c:a', 'aac',
            '-b:a', '128k',
            '-movflags', '+faststart',
            '-y',
            '-stats',
            str(output_path)
        ]

        try:
            subprocess.run(ffmpeg_command, check=True, capture_output=True)
            logging.info(f"Video compressed successfully: {output_path}")
            return True
        except subprocess.CalledProcessError as e:
            logging.error(
                f"Error compressing video: {e.stderr.decode() if e.stderr else str(e)}")
            return False

    else:
        logging.error(f"Unsupported file type: {file_ext}")
        return False


def main():
    setup_logging()
    parser = argparse.ArgumentParser(description="Compress the specified file")
    parser.add_argument("--level", type=int, default=3, help="Compression level (1-5)")
    parser.add_argument("path", help="The file to compress")
    args = parser.parse_args()

    try:
        file_path = Path(args.path).resolve()
        logging.info(f"Processing file: {file_path} with compression level {args.level}")
        compress_file(file_path, args.level)
    except Exception as e:
        logging.error(f"An error occurred: {e}")
        input("Press Enter to exit...")


if __name__ == '__main__':
    main()
