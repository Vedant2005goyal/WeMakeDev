from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Andaaz Se API"
    aws_region: str = "us-east-1"
    s3_bucket: str = ""
    bedrock_model_id: str = "us.amazon.nova-pro-v1:0"
    transcribe_language_options: str = "en-IN,hi-IN"
    elevenlabs_api_key: str = ""
    force_local_mode: bool = False

    base_dir: Path = Path(__file__).resolve().parent.parent
    media_dir: Path = base_dir / "media"
    uploads_dir: Path = media_dir / "uploads"
    sessions_dir: Path = media_dir / "sessions"
    demo_dir: Path = media_dir / "demo"
    voices_dir: Path = media_dir / "voices"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()

for directory in (
    settings.media_dir,
    settings.uploads_dir,
    settings.sessions_dir,
    settings.demo_dir,
    settings.voices_dir,
):
    directory.mkdir(parents=True, exist_ok=True)
