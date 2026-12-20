import shutil
import subprocess
from pathlib import Path


def is_ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def probe_duration(video_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not res.stdout.strip():
        return 30.0
    try:
        return max(1.0, float(res.stdout.strip()))
    except ValueError:
        return 30.0


def has_audio_stream(video_path: Path) -> bool:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a",
        "-show_entries",
        "stream=index",
        "-of",
        "csv=p=0",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return bool(res.stdout.strip())


def extract_keyframe(video_path: Path, timestamp_sec: float, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    safe_ts = max(0.0, timestamp_sec)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{safe_ts:.2f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return output_path


def extract_step_clip(
    video_path: Path, start_sec: float, end_sec: float, output_path: Path
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    safe_start = max(0.0, start_sec)
    duration = max(1.5, end_sec - safe_start)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{safe_start:.2f}",
        "-t",
        f"{duration:.2f}",
        "-i",
        str(video_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return output_path


def extract_audio_wav(video_path: Path, output_path: Path) -> Path | None:
    if not has_audio_stream(video_path):
        return None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, check=False)
    return output_path if res.returncode == 0 and output_path.exists() else None


def format_timestamp(seconds: float) -> str:
    total = int(round(max(0.0, seconds)))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"
