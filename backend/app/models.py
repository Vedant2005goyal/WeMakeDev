from typing import Literal
from pydantic import BaseModel, Field


class TranscriptCue(BaseModel):
    id: str
    timestamp_sec: float
    timestamp_label: str
    spoken_phrase: str
    cue_type: Literal["vague_quantity", "sensory_state", "guardrail"]
    visual_observation: str
    resolved_value: str
    confidence: float = Field(ge=0.0, le=1.0)
    frame_url: str


class CalibratedIngredient(BaseModel):
    id: str
    name: str
    dadi_phrase: str
    base_amount: float
    unit: str
    display_amount: str
    timestamp_sec: float
    timestamp_label: str
    confidence: float
    visual_reasoning: str
    frame_url: str


class RecipeStep(BaseModel):
    step_number: int
    title: str
    timestamp_start: float
    timestamp_end: float
    timestamp_label: str
    dadi_quote: str
    first_timer_instruction: str
    visual_cues: list[str]
    acoustic_cue: str | None = None
    guardrail_warning: str | None = None
    target_frame_url: str
    clip_url: str
    is_critical_checkpoint: bool = False
    linked_ingredient_ids: list[str] = Field(default_factory=list)


class AgentTraceItem(BaseModel):
    agent_name: str
    aws_service: str
    duration_ms: int
    summary: str
    artifacts_produced: list[str]


class RecipeAnalysisResponse(BaseModel):
    recipe_id: str
    title: str
    subtitle: str
    execution_mode: Literal["aws", "local_fallback"]
    aws_details: str
    base_servings: int
    video_url: str
    video_duration_sec: float
    transcript_full: str
    cues: list[TranscriptCue]
    ingredients: list[CalibratedIngredient]
    steps: list[RecipeStep]
    agent_trace: list[AgentTraceItem]
    scaling_note_template: str


class PanCheckResponse(BaseModel):
    status: Literal["ready", "almost", "too_early", "overdone"]
    readiness_score: int = Field(ge=0, le=100)
    headline: str
    feedback: str
    next_action: str
    visual_metrics: dict[str, str | float]
    execution_mode: Literal["aws", "local_fallback"]


class DadiVoiceProfile(BaseModel):
    voice_profile_id: str
    display_name: str
    sample_audio_url: str
    duration_sec: float
    cloned_voice_id: str | None = None
    voice_engine: Literal["elevenlabs_clone", "aws_polly", "browser_tts"]
    status_note: str


class DadiAdviceResponse(BaseModel):
    session_id: str
    check_number: int
    dish_name: str
    status: Literal["ready", "almost", "too_early", "rescue_needed", "overdone"]
    readiness_score: int = Field(ge=0, le=100)
    headline: str
    dadi_message: str
    beginner_explanation: str
    immediate_actions: list[str]
    flame_setting: Literal["off", "simmer_low", "medium", "medium_high"]
    progression_note: str | None = None
    visual_metrics: dict[str, str | float]
    photo_url: str
    audio_url: str | None = None
    voice_engine: Literal["elevenlabs_clone", "aws_polly", "browser_tts"]
    execution_mode: Literal["aws", "local_fallback"]


class HealthResponse(BaseModel):
    status: str
    execution_mode: Literal["aws", "local_fallback"]
    aws_credentials_found: bool
    s3_bucket_configured: bool
    elevenlabs_configured: bool
    ffmpeg_available: bool
    strands_available: bool
    bedrock_model_id: str
