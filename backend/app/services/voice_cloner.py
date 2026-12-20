import json
import subprocess
import uuid
from pathlib import Path

import boto3
import httpx
from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings
from app.models import DadiVoiceProfile
from app.services.aws_pipeline import check_aws_credentials
from app.services.media import probe_duration

_INDEX_PATH = settings.voices_dir / "profiles.json"


def _to_media_url(path: Path) -> str:
    rel = path.relative_to(settings.media_dir)
    return f"/media/{rel.as_posix()}"


def _load_profiles() -> dict[str, dict]:
    if not _INDEX_PATH.exists():
        return {}
    try:
        return json.loads(_INDEX_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_profiles(data: dict[str, dict]) -> None:
    _INDEX_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _normalize_to_mp3(src_path: Path, dest_mp3: Path) -> Path:
    dest_mp3.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(src_path),
        "-vn",
        "-ar",
        "22050",
        "-ac",
        "1",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "128k",
        str(dest_mp3),
    ]
    res = subprocess.run(cmd, capture_output=True, check=False)
    if res.returncode == 0 and dest_mp3.exists():
        return dest_mp3
    # Fallback copy if ffmpeg couldn't transcode (e.g., raw wav edge case)
    if src_path != dest_mp3:
        dest_mp3.write_bytes(src_path.read_bytes())
    return dest_mp3


def _create_elevenlabs_clone(sample_mp3: Path, display_name: str) -> str | None:
    if not settings.elevenlabs_api_key:
        return None
    try:
        with sample_mp3.open("rb") as f:
            resp = httpx.post(
                "https://api.elevenlabs.io/v1/voices/add",
                headers={"xi-api-key": settings.elevenlabs_api_key},
                data={
                    "name": f"AndaazSe-{display_name}-{uuid.uuid4().hex[:6]}",
                    "description": "Enrolled family elder voice for Andaaz Se kitchen guidance",
                },
                files={"files": (sample_mp3.name, f, "audio/mpeg")},
                timeout=30.0,
            )
        if resp.status_code in (200, 201):
            return resp.json().get("voice_id")
    except Exception:
        pass
    return None


def enroll_dadi_voice(raw_audio_path: Path, display_name: str = "Dadi") -> DadiVoiceProfile:
    profile_id = uuid.uuid4().hex[:10]
    sample_mp3 = settings.voices_dir / f"{profile_id}_sample.mp3"
    _normalize_to_mp3(raw_audio_path, sample_mp3)
    duration = round(probe_duration(sample_mp3), 1)

    cloned_id = _create_elevenlabs_clone(sample_mp3, display_name)
    has_aws = check_aws_credentials()

    if cloned_id:
        engine = "elevenlabs_clone"
        note = f"Cloned {display_name}'s voice via ElevenLabs Instant Voice Cloning ({duration}s sample)."
    elif has_aws:
        engine = "aws_polly"
        note = (
            f"Saved {display_name}'s {duration}s voice reference. Using AWS Polly 'Kajal' (en-IN) "
            "(add ELEVENLABS_API_KEY in .env for exact voice cloning)."
        )
    else:
        engine = "browser_tts"
        note = (
            f"Saved {display_name}'s {duration}s voice sample locally. Using browser Hinglish TTS "
            "(add ELEVENLABS_API_KEY in .env for true voice cloning)."
        )

    profile = DadiVoiceProfile(
        voice_profile_id=profile_id,
        display_name=display_name.strip() or "Dadi",
        sample_audio_url=_to_media_url(sample_mp3),
        duration_sec=duration,
        cloned_voice_id=cloned_id,
        voice_engine=engine,
        status_note=note,
    )

    profiles = _load_profiles()
    profiles["_active_id"] = profile_id
    profiles[profile_id] = profile.model_dump()
    _save_profiles(profiles)
    return profile


def get_active_voice_profile() -> DadiVoiceProfile | None:
    profiles = _load_profiles()
    active_id = profiles.get("_active_id")
    if not active_id or active_id not in profiles:
        return None
    try:
        return DadiVoiceProfile(**profiles[active_id])
    except Exception:
        return None


def get_voice_engine_default() -> str:
    active = get_active_voice_profile()
    if active:
        return active.voice_engine
    if check_aws_credentials():
        return "aws_polly"
    return "browser_tts"


def synthesize_dadi_speech(
    text: str,
    voice_profile_id: str | None,
    out_path: Path,
) -> tuple[str | None, str]:
    profiles = _load_profiles()
    profile_data = (
        profiles.get(voice_profile_id)
        if voice_profile_id and voice_profile_id in profiles
        else (profiles.get(profiles.get("_active_id", "")) if profiles.get("_active_id") else None)
    )

    # Tier 1: ElevenLabs Instant Voice Clone
    if profile_data and profile_data.get("cloned_voice_id") and settings.elevenlabs_api_key:
        voice_id = profile_data["cloned_voice_id"]
        try:
            resp = httpx.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={
                    "xi-api-key": settings.elevenlabs_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.45, "similarity_boost": 0.8},
                },
                timeout=30.0,
            )
            if resp.status_code == 200 and resp.content:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(resp.content)
                return _to_media_url(out_path), "elevenlabs_clone"
        except Exception:
            pass

    # Tier 2: AWS Polly Indian Bilingual Neural Voice (Kajal)
    if check_aws_credentials():
        try:
            polly = boto3.client("polly", region_name=settings.aws_region)
            resp = polly.synthesize_speech(
                Text=text,
                OutputFormat="mp3",
                VoiceId="Kajal",
                Engine="neural",
                LanguageCode="en-IN",
            )
            stream = resp.get("AudioStream")
            if stream:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(stream.read())
                return _to_media_url(out_path), "aws_polly"
        except (BotoCoreError, ClientError):
            pass

    # Tier 3: Zero-config Browser SpeechSynthesis fallback
    return None, "browser_tts"
