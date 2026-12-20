import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.models import (
    DadiAdviceResponse,
    DadiVoiceProfile,
    HealthResponse,
    PanCheckResponse,
    RecipeAnalysisResponse,
)
from app.services.aws_pipeline import (
    STRANDS_AVAILABLE,
    analyze_recipe_video,
    check_aws_credentials,
    compare_pan_photo,
    get_execution_mode,
)
from app.services.dadi_advisor import assess_cooking_status
from app.services.demo_assets import ensure_demo_assets
from app.services.media import is_ffmpeg_available
from app.services.voice_cloner import (
    enroll_dadi_voice,
    get_active_voice_profile,
    get_voice_engine_default,
)

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/media", StaticFiles(directory=str(settings.media_dir)), name="media")


@app.on_event("startup")
def startup_event() -> None:
    if is_ffmpeg_available():
        ensure_demo_assets()


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    mode, has_creds = get_execution_mode()
    return HealthResponse(
        status="ok",
        execution_mode=mode,
        aws_credentials_found=has_creds,
        s3_bucket_configured=bool(settings.s3_bucket),
        elevenlabs_configured=bool(settings.elevenlabs_api_key),
        ffmpeg_available=is_ffmpeg_available(),
        strands_available=STRANDS_AVAILABLE,
        bedrock_model_id=settings.bedrock_model_id,
    )


@app.get("/api/demo/samples")
def get_demo_samples() -> dict:
    assets = ensure_demo_assets()
    return {
        "demo_video_url": "/media/demo/demo_gajar_halwa.mp4",
        "pan_samples": [
            {
                "id": "too_watery",
                "label": "Watery Early Carrots",
                "image_url": "/media/demo/pan_too_watery.jpg",
                "path_key": "pan_too_watery",
            },
            {
                "id": "almost_ready",
                "label": "Almost Dry (2-3 min left)",
                "image_url": "/media/demo/pan_almost_ready.jpg",
                "path_key": "pan_almost_ready",
            },
            {
                "id": "ready_for_milk",
                "label": "Glossy & Ready for Milk",
                "image_url": "/media/demo/pan_ready_for_milk.jpg",
                "path_key": "pan_ready_for_milk",
            },
        ],
        "assets_ready": all(p.exists() for p in assets.values()),
    }


@app.post("/api/recipes/analyze", response_model=RecipeAnalysisResponse)
async def analyze_recipe(
    use_demo: bool = Form(default=True),
    hinglish_notes: str = Form(default=""),
    video: UploadFile | None = File(default=None),
) -> RecipeAnalysisResponse:
    if not is_ffmpeg_available():
        raise HTTPException(status_code=500, detail="ffmpeg is required on PATH")

    if video is not None and video.filename:
        ext = Path(video.filename).suffix or ".mp4"
        dest = settings.uploads_dir / f"{uuid.uuid4().hex[:10]}{ext}"
        with dest.open("wb") as out:
            shutil.copyfileobj(video.file, out)
        return analyze_recipe_video(dest, is_demo=False, hinglish_notes=hinglish_notes)

    if use_demo:
        assets = ensure_demo_assets()
        return analyze_recipe_video(assets["video"], is_demo=True)

    raise HTTPException(status_code=400, detail="Provide either a video upload or use_demo=true")


@app.post("/api/pan-check", response_model=PanCheckResponse)
async def pan_check(
    step_context: str = Form(default="Carrots before adding milk"),
    target_frame_url: str = Form(default=""),
    sample_key: str = Form(default=""),
    photo: UploadFile | None = File(default=None),
) -> PanCheckResponse:
    assets = ensure_demo_assets()

    if photo is not None and photo.filename:
        ext = Path(photo.filename).suffix or ".jpg"
        user_img = settings.uploads_dir / f"pan_{uuid.uuid4().hex[:10]}{ext}"
        with user_img.open("wb") as out:
            shutil.copyfileobj(photo.file, out)
    elif sample_key in ("pan_too_watery", "pan_almost_ready", "pan_ready_for_milk"):
        user_img = assets[sample_key]
    else:
        raise HTTPException(status_code=400, detail="Upload a pan photo or pick a sample_key")

    target_path: Path | None = None
    if target_frame_url.startswith("/media/"):
        candidate = settings.media_dir / target_frame_url.removeprefix("/media/")
        if candidate.exists():
            target_path = candidate

    return compare_pan_photo(user_img, target_path, step_context)


@app.get("/api/dadi-voice/status")
def dadi_voice_status() -> dict:
    active = get_active_voice_profile()
    return {
        "enrolled": active is not None,
        "voice_engine": get_voice_engine_default(),
        "elevenlabs_configured": bool(settings.elevenlabs_api_key),
        "profile": active.model_dump() if active else None,
    }


@app.post("/api/dadi-voice/enroll", response_model=DadiVoiceProfile)
async def dadi_voice_enroll(
    display_name: str = Form(default="Dadi"),
    audio: UploadFile = File(...),
) -> DadiVoiceProfile:
    if not audio.filename:
        raise HTTPException(status_code=400, detail="Audio file is required")
    ext = Path(audio.filename).suffix or ".webm"
    raw_dest = settings.voices_dir / f"raw_{uuid.uuid4().hex[:10]}{ext}"
    with raw_dest.open("wb") as out:
        shutil.copyfileobj(audio.file, out)
    return enroll_dadi_voice(raw_dest, display_name=display_name)


@app.post("/api/dadi-assist", response_model=DadiAdviceResponse)
async def dadi_assist(
    dish_name: str = Form(default="Gajar ka Halwa"),
    step_context: str = Form(default=""),
    user_status_note: str = Form(default=""),
    language_mode: str = Form(default="hinglish"),
    session_id: str = Form(default=""),
    voice_profile_id: str = Form(default=""),
    target_frame_url: str = Form(default=""),
    sample_key: str = Form(default=""),
    photo: UploadFile | None = File(default=None),
) -> DadiAdviceResponse:
    assets = ensure_demo_assets()

    if photo is not None and photo.filename:
        ext = Path(photo.filename).suffix or ".jpg"
        user_img = settings.uploads_dir / f"dadi_check_{uuid.uuid4().hex[:10]}{ext}"
        with user_img.open("wb") as out:
            shutil.copyfileobj(photo.file, out)
    elif sample_key in ("pan_too_watery", "pan_almost_ready", "pan_ready_for_milk"):
        user_img = assets[sample_key]
    else:
        raise HTTPException(status_code=400, detail="Upload/snap a pan photo or pick a sample_key")

    target_path: Path | None = None
    if target_frame_url.startswith("/media/"):
        candidate = settings.media_dir / target_frame_url.removeprefix("/media/")
        if candidate.exists():
            target_path = candidate

    return assess_cooking_status(
        user_img_path=user_img,
        dish_name=dish_name,
        step_context=step_context,
        user_status_note=user_status_note,
        language_mode=language_mode,
        session_id=session_id,
        voice_profile_id=voice_profile_id.strip() or None,
        target_frame_path=target_path,
    )
