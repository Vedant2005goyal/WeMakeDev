import colorsys
import json
import re
import uuid
from pathlib import Path

from PIL import Image

from app.config import settings
from app.models import DadiAdviceResponse
from app.services.aws_pipeline import (
    STRANDS_AVAILABLE,
    _measure_pan_visuals,
    get_execution_mode,
)
from app.services.voice_cloner import synthesize_dadi_speech

if STRANDS_AVAILABLE:
    from strands import Agent
    from strands.models import BedrockModel

# In-memory check history keyed by session_id
_SESSION_HISTORY: dict[str, list[dict]] = {}


def _to_media_url(path: Path) -> str:
    rel = path.relative_to(settings.media_dir)
    return f"/media/{rel.as_posix()}"


def _analyze_kitchen_photo(image_path: Path) -> dict[str, float]:
    """Combine core pan metrics with dairy/tadka/texture ratios for multi-dish assessment."""
    base = _measure_pan_visuals(image_path)
    with Image.open(image_path).convert("RGB") as im:
        resized = im.resize((240, 135))
        w, h = resized.size
        cx, cy = w / 2.0, h / 2.0 + 1.5
        px = resized.load()

        total = 0
        creamy_white = 0
        golden_tadka = 0

        for y in range(h):
            for x in range(w):
                dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                if dist > 42:
                    continue
                r, g, b = px[x, y]
                _, sat, val = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                total += 1
                if val > 0.72 and sat < 0.25:
                    creamy_white += 1
                elif r > 175 and g > 125 and b < 75 and sat > 0.45:
                    golden_tadka += 1

        total = max(1, total)
        base["creamy_white_pct"] = round((creamy_white / total) * 100, 1)
        base["golden_tadka_pct"] = round((golden_tadka / total) * 100, 1)
    return base


def _build_progression_note(history: list[dict], current_metrics: dict[str, float]) -> str | None:
    if not history:
        return None
    prev = history[-1]
    prev_m = prev["metrics"]
    prev_moist = prev_m.get("edge_moisture_pct", 0.0)
    curr_moist = current_metrics.get("edge_moisture_pct", 0.0)
    prev_deep = prev_m.get("deep_saffron_pct", 0.0)
    curr_deep = current_metrics.get("deep_saffron_pct", 0.0)

    parts: list[str] = []
    if prev_moist - curr_moist >= 2.0:
        parts.append(f"edge moisture dropped from {prev_moist}% to {curr_moist}%")
    if curr_deep - prev_deep >= 8.0:
        parts.append(f"deep caramelized color jumped from {prev_deep}% to {curr_deep}%")
    if not parts:
        return f"Compared to Check #{prev['check_number']} ({prev['status'].replace('_', ' ')}), keep stirring steadily."
    return f"Progress since Check #{prev['check_number']}: " + " and ".join(parts) + "."


def _dadi_advice_via_strands(
    user_img_path: Path,
    target_frame_path: Path | None,
    dish_name: str,
    step_context: str,
    user_status_note: str,
    language_mode: str,
    history: list[dict],
) -> dict | None:
    if not STRANDS_AVAILABLE:
        return None
    model = BedrockModel(model_id=settings.bedrock_model_id, region_name=settings.aws_region)
    lang_instruction = (
        "Write dadi_message in warm, affectionate Indian Hinglish (e.g. 'Arre beta, ghabrao mat...')."
        if language_mode == "hinglish"
        else "Write dadi_message in warm, reassuring plain English like a caring Indian grandmother."
    )
    agent = Agent(
        model=model,
        system_prompt=(
            "You are a warm, wise Indian Dadi helping your grandchild cook over a video/photo check-in. "
            f"{lang_instruction} Always keep them calm and give concrete stove-level rescue or next-step advice. "
            "Return ONLY valid JSON with keys: status (ready|almost|too_early|rescue_needed|overdone), "
            "readiness_score (0-100), headline, dadi_message, beginner_explanation, "
            "immediate_actions (list of 2-3 short strings), flame_setting (off|simmer_low|medium|medium_high)."
        ),
    )

    prev_summary = (
        f"Previous check #{history[-1]['check_number']}: {history[-1]['status']} ({history[-1]['user_note']})"
        if history
        else "First check in this kitchen session."
    )
    content: list[dict] = [
        {
            "text": (
                f"Dish: {dish_name}\n"
                f"Step context: {step_context}\n"
                f"User's current note/problem: {user_status_note or 'Just checking if this looks right.'}\n"
                f"Session history: {prev_summary}"
            )
        }
    ]
    if target_frame_path and target_frame_path.exists():
        content.append({"text": "Reference frame (what it should look like):"})
        content.append({"image": {"format": "jpeg", "source": {"bytes": target_frame_path.read_bytes()}}})
    content.append({"text": "User's current pan photo:"})
    content.append({"image": {"format": "jpeg", "source": {"bytes": user_img_path.read_bytes()}}})

    raw = str(agent(content))
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        return json.loads(raw[start : end + 1])
    return None


def _local_dadi_reasoning(
    metrics: dict[str, float],
    dish_name: str,
    step_context: str,
    user_status_note: str,
    language_mode: str,
) -> dict:
    note = user_status_note.lower()
    dish = dish_name.lower()
    deep = metrics["deep_saffron_pct"]
    mid = metrics["mid_orange_pct"]
    pale = metrics["pale_carrot_pct"]
    moisture = metrics["edge_moisture_pct"]
    char = metrics["dark_char_pct"]
    creamy = metrics["creamy_white_pct"]
    golden = metrics["golden_tadka_pct"]

    hinglish = language_mode == "hinglish"

    # 1. Explicit panic / symptom rescues first
    if any(k in note for k in ("split", "phat", "curdl", "phata")):
        return {
            "status": "rescue_needed",
            "readiness_score": 42,
            "headline": "Rescue Mode — Calm Down & Stabilize the Dairy",
            "dadi_message": (
                "Arre beta, bilkul mat ghabrao! Gas turant bilkul dheemi kar do — tez aanch ya thanda doodh "
                "seedha garam kadhai mein daalne se aisa hota hai. Dheere-dheere chalao, sab theek ho jayega."
                if hinglish
                else "Don't panic, sweetheart! Turn the burner down to the lowest setting right away—this happens when milk meets high heat too fast. Keep stirring gently and we can save it."
            ),
            "beginner_explanation": "Milk proteins tightened from thermal shock or high heat. Lowering heat and stirring in a spoon of warm water or malai/ghee relaxes the curds.",
            "immediate_actions": [
                "Drop flame to lowest simmer immediately and stir continuously for 45 seconds.",
                "If lumps look grainy, whisk 1 tbsp warm milk or malai smoothly and fold it in.",
                "Never cover the pan right now—let gentle evaporation bring back the creamy texture.",
            ],
            "flame_setting": "simmer_low",
        }

    if any(k in note for k in ("stick", "chipak", "burn", "jal", "smoke", "dhua")) or (
        char > 30 and deep < 15
    ):
        return {
            "status": "overdone",
            "readiness_score": 32,
            "headline": "Stop Heat! Bottom Is Starting to Stick",
            "dadi_message": (
                "Arey beta gas band karo ek minute! Neeche se lagne laga hai — par chinta mat karo, "
                "upar ka bacha lo aur thoda ghee ya garam paani side se daal ke chhudao."
                if hinglish
                else "Turn the heat off for a moment! It's catching at the bottom—don't scrape burnt bits up, just add a splash of ghee or warm water along the edges."
            ),
            "beginner_explanation": f"Dark/scorched tone ratio reached {char}% in the pan center, meaning surface moisture is gone and solids are browning too fast.",
            "immediate_actions": [
                "Switch flame OFF for 30 seconds so residual kadhai heat stops scorching.",
                "Add 1 tsp desi ghee (or 2 tbsp warm water for curries/dal) along the pan rim.",
                "Gently lift only the unburnt top layer; restart on lowest simmer.",
            ],
            "flame_setting": "off",
        }

    if "dal" in dish or "tadka" in note:
        if golden > 18 and char < 15:
            return {
                "status": "ready",
                "readiness_score": 88,
                "headline": "Tadka Looks Fragrant & Golden!",
                "dadi_message": (
                    "Wah beta, bilkul sahi rang aaya hai! Jeera aur lehsun sunehra ho gaya hai — ab gas band karke "
                    "lal mirch daalo aur seedha dal mein chhaunk laga do."
                    if hinglish
                    else "That golden color is spot on! The tempering looks fragrant without burning—turn off the flame before adding red chili powder and pour straight over the dal."
                ),
                "beginner_explanation": f"Golden oil/spice tones ({golden}%) with low dark charring ({char}%) show optimal aromatic browning.",
                "immediate_actions": [
                    "Turn flame OFF before adding Kashmiri red chili powder so it doesn't turn bitter.",
                    "Pour sizzling tadka into the warm dal and cover with a lid for 2 minutes to trap the aroma.",
                ],
                "flame_setting": "off",
            }
        return {
            "status": "almost",
            "readiness_score": 66,
            "headline": "Let the Tadka Crisp Up a Little More",
            "dadi_message": (
                "Abhi thoda kachcha hai beta — dheemi aanch pe 1 minute aur bhuno jab tak sarson/jeera "
                "chhatak ke sunehra na ho jaaye."
                if hinglish
                else "Almost there—give it another 45–60 seconds on low-medium heat until the aromatics turn warm golden and smell nutty."
            ),
            "beginner_explanation": f"Golden tadka ratio is {golden}%, meaning aromatics are still sweating rather than crisping.",
            "immediate_actions": [
                "Keep flame at medium-low and swirl the tadka pan gently.",
                "Watch closely—the jump from golden to burnt takes only 15 seconds.",
            ],
            "flame_setting": "simmer_low",
        }

    if any(k in dish for k in ("chai", "milk", "kheer", "paneer")):
        if creamy > 35 and char < 12:
            return {
                "status": "ready",
                "readiness_score": 86,
                "headline": "Creamy Base Looks Rich & Even",
                "dadi_message": (
                    "Bahut badhiya dikh raha hai beta! Doodh aur masala achhe se ghul gaya hai — bas aanch "
                    "dheemi rakho aur kinare khurach ke beech mein milate raho."
                    if hinglish
                    else "This looks rich and evenly emulsified! Keep the flame gentle and scrape the creamy edges back into the center."
                ),
                "beginner_explanation": f"Creamy emulsion coverage is {creamy}% with minimal scorching ({char}%).",
                "immediate_actions": [
                    "Maintain a gentle simmer (tiny edge bubbles only).",
                    "Scrape malai from the kadhai walls every 2 minutes for extra richness.",
                ],
                "flame_setting": "simmer_low",
            }

    # Default / Gajar ka Halwa & Sauté reduction logic
    if moisture >= 6.5 or (pale > deep + mid and deep < 20) or any(
        k in note for k in ("water", "paani", "thin", "patla")
    ):
        score = max(20, min(48, int(30 + deep * 0.4 - moisture * 0.8)))
        return {
            "status": "too_early",
            "readiness_score": score,
            "headline": "Abhi Sabar Karo — Moisture Needs to Dry Out",
            "dadi_message": (
                "Arre beta abhi jaldi mat karo! Dekho kinare pe abhi bhi paani chamak raha hai. "
                "Abhi doodh daal doge toh halwa geela aur feeka banega — 4–5 minute aur khula bhuno."
                if hinglish
                else "Hold on, don't rush this step! There is still liquid pooling around the edges. Give it 4–5 more minutes uncovered so the raw moisture cooks off first."
            ),
            "beginner_explanation": (
                f"Detected {moisture}% rim moisture glare and {pale}% pale raw strands (deep saffron gloss is {deep}%). "
                "Evaporating raw juice concentrates sweetness before liquid goes in."
            ),
            "immediate_actions": [
                "Keep cooking uncovered on medium heat for 4–5 minutes.",
                "Stir every 45 seconds and push ingredients aside to verify the pan bottom stays dry.",
            ],
            "flame_setting": "medium",
        }

    if deep >= 55 and moisture < 2.5:
        milk_match = re.search(r"target milk:\s*(\d+\s*ml)", step_context, re.IGNORECASE)
        milk_amount = milk_match.group(1) if milk_match else "500 ml"
        score = min(98, int(80 + min(18, (deep - 55) * 0.45)))
        return {
            "status": "ready",
            "readiness_score": score,
            "headline": "Bilkul Sahi! Ready for the Next Step",
            "dadi_message": (
                "Shabash beta! Dekho gaajar ka rang kitna gehra aur chamakdaar ho gaya hai, aur paani bilkul "
                f"sookh gaya hai. Ab gas dheemi karke dheere-dheere {milk_amount} doodh daal do!"
                if hinglish
                else f"Spot on! Look at that deep glossy saffron sheen with zero water at the rim. Lower the flame first, then slowly pour in {milk_amount} full-fat milk."
            ),
            "beginner_explanation": (
                f"Deep saffron sheen reached {deep}% with only {moisture}% edge moisture—matching Dadi's visual checkpoint."
            ),
            "immediate_actions": [
                "Drop the flame to low-medium BEFORE pouring milk so dairy doesn't split.",
                f"Pour {milk_amount} milk in a slow stream while stirring gently.",
            ],
            "flame_setting": "simmer_low",
        }

    score = max(55, min(79, int(54 + deep * 0.3 + mid * 0.1 - moisture * 1.2)))
    return {
        "status": "almost",
        "readiness_score": score,
        "headline": "Bas Pahunchne Wale Ho — 2–3 Minutes More",
        "dadi_message": (
            "Bahut achha ja raha hai beta! Rang badalne laga hai, bas 2–3 minute aur bhuno jab tak "
            "kinare se halki nami bilkul gayab na ho jaaye."
            if hinglish
            else "You're very close! The color is deepening nicely—just 2–3 more minutes until that faint damp sheen along the pan rim disappears."
        ),
        "beginner_explanation": (
            f"Deep saffron gloss is at {deep}% ({mid}% mid-orange) with {moisture}% slight edge moisture remaining."
        ),
        "immediate_actions": [
            "Stay on medium heat and stir gently so nothing catches at the center.",
            "Snap one more photo in 2 minutes to confirm the dry glossy edge.",
        ],
        "flame_setting": "medium",
    }


def assess_cooking_status(
    user_img_path: Path,
    dish_name: str = "Gajar ka Halwa",
    step_context: str = "",
    user_status_note: str = "",
    language_mode: str = "hinglish",
    session_id: str = "",
    voice_profile_id: str | None = None,
    target_frame_path: Path | None = None,
) -> DadiAdviceResponse:
    active_session = session_id.strip() or uuid.uuid4().hex[:10]
    history = _SESSION_HISTORY.setdefault(active_session, [])
    check_num = len(history) + 1

    execution_mode, _ = get_execution_mode()
    metrics = _analyze_kitchen_photo(user_img_path)
    progression_note = _build_progression_note(history, metrics)

    advice_dict: dict | None = None
    if execution_mode == "aws":
        try:
            advice_dict = _dadi_advice_via_strands(
                user_img_path=user_img_path,
                target_frame_path=target_frame_path,
                dish_name=dish_name,
                step_context=step_context,
                user_status_note=user_status_note,
                language_mode=language_mode,
                history=history,
            )
        except Exception:
            execution_mode = "local_fallback"

    if not advice_dict:
        advice_dict = _local_dadi_reasoning(
            metrics=metrics,
            dish_name=dish_name,
            step_context=step_context,
            user_status_note=user_status_note,
            language_mode=language_mode,
        )

    # Save session check audio if ElevenLabs or Polly is active
    speech_file = settings.sessions_dir / active_session / f"dadi_check_{check_num}.mp3"
    spoken_script = f"{advice_dict['dadi_message']} {' '.join(advice_dict['immediate_actions'][:2])}"
    audio_url, voice_engine = synthesize_dadi_speech(spoken_script, voice_profile_id, speech_file)

    history.append(
        {
            "check_number": check_num,
            "status": advice_dict["status"],
            "readiness_score": int(advice_dict["readiness_score"]),
            "metrics": metrics,
            "dish_name": dish_name,
            "user_note": user_status_note,
        }
    )

    return DadiAdviceResponse(
        session_id=active_session,
        check_number=check_num,
        dish_name=dish_name,
        status=advice_dict["status"],
        readiness_score=int(advice_dict["readiness_score"]),
        headline=advice_dict["headline"],
        dadi_message=advice_dict["dadi_message"],
        beginner_explanation=advice_dict["beginner_explanation"],
        immediate_actions=list(advice_dict["immediate_actions"]),
        flame_setting=advice_dict["flame_setting"],
        progression_note=progression_note,
        visual_metrics=metrics,
        photo_url=_to_media_url(user_img_path),
        audio_url=audio_url,
        voice_engine=voice_engine,
        execution_mode=execution_mode,
    )
