import math
import random
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.config import settings
from app.services.media import has_audio_stream


def _load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for candidate in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                pass
    return ImageFont.load_default()


def _draw_kadhai_scene(
    stage: str,
    progress: float,
    width: int = 960,
    height: int = 540,
    subtitle: str = "",
    spoon_fill: float = 0.0,
) -> Image.Image:
    """Render an anti-aliased overhead kadhai scene at 2x scale and downsample for crisp edges."""
    scale = 2
    W, H = width * scale, height * scale
    img = Image.new("RGB", (W, H), (34, 29, 25))
    draw = ImageDraw.Draw(img)

    # Soft warm stone countertop vignette
    for ring in range(18, 0, -1):
        frac = ring / 18.0
        tone = int(30 + (1.0 - frac) * 18)
        rx = int(W * 0.65 * frac)
        ry = int(H * 0.72 * frac)
        draw.ellipse((W // 2 - rx, H // 2 - ry, W // 2 + rx, H // 2 + ry), fill=(tone + 8, tone + 3, tone))

    cx, cy = W // 2, H // 2 + 8

    # Subtle warm burner underglow
    draw.ellipse((cx - 425, cy - 425, cx + 425, cy + 425), fill=(115, 52, 24))
    draw.ellipse((cx - 404, cy - 404, cx + 404, cy + 404), fill=(48, 42, 38))

    # Brushed steel side handles (rounded & subtle)
    draw.rounded_rectangle((cx - 470, cy - 44, cx - 355, cy + 44), radius=36, fill=(138, 142, 148))
    draw.rounded_rectangle((cx + 355, cy - 44, cx + 470, cy + 44), radius=36, fill=(138, 142, 148))
    draw.rounded_rectangle((cx - 452, cy - 22, cx - 378, cy + 22), radius=18, fill=(38, 33, 29))
    draw.rounded_rectangle((cx + 378, cy - 22, cx + 452, cy + 22), radius=18, fill=(38, 33, 29))

    # Kadhai metallic rim + deep interior gradient
    draw.ellipse((cx - 392, cy - 392, cx + 392, cy + 392), fill=(176, 180, 186))
    draw.ellipse((cx - 374, cy - 374, cx + 374, cy + 374), fill=(122, 125, 130))
    draw.ellipse((cx - 360, cy - 360, cx + 360, cy + 360), fill=(58, 52, 48))

    pan_r = 336
    if stage == "ghee":
        draw.ellipse((cx - 295, cy - 295, cx + 295, cy + 295), fill=(228, 178, 54))
        draw.ellipse((cx - 230, cy - 230, cx + 230, cy + 230), fill=(244, 204, 86))
        shimmer_x = cx - 70 + int(32 * math.sin(progress * 6.28))
        draw.ellipse((shimmer_x, cy - 110, shimmer_x + 90, cy - 55), fill=(255, 240, 170))
    elif stage in ("raw_carrots", "watery"):
        draw.ellipse((cx - pan_r, cy - pan_r, cx + pan_r, cy + pan_r), fill=(196, 140, 102))
        draw.ellipse((cx - 300, cy - 300, cx + 300, cy + 300), fill=(230, 112, 42))
        # Subtle watery sheen along rim (preserving detector sensitivity)
        for a in range(0, 360, 16):
            rad = math.radians(a + progress * 25)
            wx = cx + int(312 * math.cos(rad))
            wy = cy + int(312 * math.sin(rad))
            draw.ellipse((wx - 22, wy - 13, wx + 22, wy + 13), fill=(242, 236, 224))
        strand_rng = random.Random(101)
        for _ in range(520):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 286)
            sx = cx + int(dist * math.cos(ang))
            sy = cy + int(dist * math.sin(ang))
            ex = sx + strand_rng.randint(-26, 26)
            ey = sy + strand_rng.randint(-26, 26)
            tone = strand_rng.choice([(245, 128, 44), (222, 86, 28), (252, 154, 72)])
            draw.line((sx, sy, ex, ey), fill=tone, width=5)
    elif stage == "almost":
        draw.ellipse((cx - 318, cy - 318, cx + 318, cy + 318), fill=(196, 72, 18))
        strand_rng = random.Random(202)
        for _ in range(500):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 294)
            sx = cx + int(dist * math.cos(ang))
            sy = cy + int(dist * math.sin(ang))
            ex = sx + strand_rng.randint(-22, 22)
            ey = sy + strand_rng.randint(-22, 22)
            tone = strand_rng.choice([(226, 86, 22), (186, 62, 14), (242, 112, 34)])
            draw.line((sx, sy, ex, ey), fill=tone, width=5)
        for a in (25, 150, 265):
            rad = math.radians(a)
            wx = cx + int(292 * math.cos(rad))
            wy = cy + int(292 * math.sin(rad))
            draw.ellipse((wx - 16, wy - 10, wx + 16, wy + 10), fill=(246, 228, 198))
    elif stage == "ready":
        draw.ellipse((cx - 310, cy - 310, cx + 310, cy + 310), fill=(176, 54, 10))
        strand_rng = random.Random(303)
        for _ in range(560):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 286)
            sx = cx + int(dist * math.cos(ang))
            sy = cy + int(dist * math.sin(ang))
            ex = sx + strand_rng.randint(-20, 20)
            ey = sy + strand_rng.randint(-20, 20)
            tone = strand_rng.choice([(208, 66, 14), (164, 46, 8), (235, 96, 20)])
            draw.line((sx, sy, ex, ey), fill=tone, width=5)
        for gx, gy in ((cx - 90, cy - 70), (cx + 110, cy + 40), (cx - 20, cy + 130)):
            draw.ellipse((gx - 18, gy - 9, gx + 18, gy + 9), fill=(255, 196, 74))
    elif stage == "milk":
        draw.ellipse((cx - 330, cy - 330, cx + 330, cy + 330), fill=(245, 224, 194))
        draw.ellipse((cx - 260, cy - 260, cx + 260, cy + 260), fill=(238, 142, 76))
        strand_rng = random.Random(404)
        for _ in range(340):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 250)
            sx = cx + int(dist * math.cos(ang))
            sy = cy + int(dist * math.sin(ang))
            draw.line((sx, sy, sx + 18, sy + 12), fill=(212, 76, 22), width=5)
        for bx, by in ((cx - 150, cy - 170), (cx + 160, cy - 110), (cx + 50, cy + 190)):
            r = 14 + int(7 * math.sin(progress * 6.28))
            draw.ellipse((bx - r, by - r, bx + r, by + r), outline=(255, 250, 240), width=4)
    else:
        draw.ellipse((cx - 320, cy - 320, cx + 320, cy + 320), fill=(156, 44, 10))
        strand_rng = random.Random(505)
        for _ in range(520):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 290)
            sx = cx + int(dist * math.cos(ang))
            sy = cy + int(dist * math.sin(ang))
            tone = strand_rng.choice([(188, 56, 14), (138, 36, 8), (218, 86, 24)])
            draw.line((sx, sy, sx + 18, sy - 12), fill=tone, width=5)
        for _ in range(36):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 245)
            px = cx + int(dist * math.cos(ang))
            py = cy + int(dist * math.sin(ang))
            draw.ellipse((px - 11, py - 7, px + 11, py + 7), fill=(246, 232, 198))
        for _ in range(30):
            ang = strand_rng.uniform(0, 2 * math.pi)
            dist = strand_rng.uniform(0, 235)
            px = cx + int(dist * math.cos(ang))
            py = cy + int(dist * math.sin(ang))
            draw.ellipse((px - 13, py - 5, px + 13, py + 5), fill=(122, 178, 72))

    if spoon_fill > 0:
        sx, sy = cx + 190, cy - 150
        draw.line((sx + 74, sy - 74, sx + 285, sy - 205), fill=(208, 214, 222), width=22)
        draw.ellipse((sx - 74, sy - 50, sx + 82, sy + 50), fill=(196, 202, 210), outline=(235, 240, 246), width=5)
        inner_r = int(54 * spoon_fill)
        fill_col = (242, 196, 62) if stage == "ghee" else (240, 232, 210)
        draw.ellipse((sx - inner_r, sy - int(inner_r * 0.65), sx + inner_r, sy + int(inner_r * 0.65)), fill=fill_col)

    # Downsample 2x -> 1x with Lanczos for crisp anti-aliased finish
    img = img.resize((width, height), Image.Resampling.LANCZOS)
    img = img.filter(ImageFilter.GaussianBlur(radius=0.25))
    draw = ImageDraw.Draw(img)

    font_sm = _load_font(14)
    font_md = _load_font(17)

    if subtitle:
        draw.rounded_rectangle((44, height - 56, width - 44, height - 18), radius=10, fill=(20, 17, 15))
        draw.text((64, height - 46), subtitle, fill=(248, 241, 228), font=font_md)
    else:
        draw.rounded_rectangle((20, 16, 172, 42), radius=8, fill=(20, 17, 15))
        draw.text((32, 21), "DADI KITCHEN", fill=(242, 234, 222), font=font_sm)

    return img


def ensure_demo_assets(force_regen: bool = False) -> dict[str, Path]:
    """Create the Gajar ka Halwa demo video and 3 pan test photos once via Pillow + ffmpeg."""
    demo_dir = settings.demo_dir
    demo_dir.mkdir(parents=True, exist_ok=True)

    video_path = demo_dir / "demo_gajar_halwa.mp4"
    pan_watery = demo_dir / "pan_too_watery.jpg"
    pan_almost = demo_dir / "pan_almost_ready.jpg"
    pan_ready = demo_dir / "pan_ready_for_milk.jpg"

    if force_regen:
        for p in (video_path, pan_watery, pan_almost, pan_ready):
            if p.exists():
                p.unlink()

    if not pan_watery.exists():
        _draw_kadhai_scene("watery", 0.3, subtitle="Sample: Watery carrots (too early)").save(
            pan_watery, quality=92
        )
    if not pan_almost.exists():
        _draw_kadhai_scene("almost", 0.6, subtitle="Sample: Almost dry (2-3 min left)").save(
            pan_almost, quality=92
        )
    if not pan_ready.exists():
        _draw_kadhai_scene("ready", 0.9, subtitle="Sample: Glossy & dry (ready for milk)").save(
            pan_ready, quality=92
        )

    if video_path.exists() and not has_audio_stream(video_path):
        video_path.unlink()

    if not video_path.exists():
        frames_dir = demo_dir / "_frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        fps = 4
        total_seconds = 32
        total_frames = fps * total_seconds

        for idx in range(total_frames):
            t = idx / fps
            if t < 6.0:
                stage = "ghee"
                sub = 'Dadi: "Bas thoda sa desi ghee daalo kadhai mein..."'
                spoon = 0.72 if 2.0 <= t <= 5.5 else 0.0
                prog = t / 6.0
            elif t < 14.0:
                stage = "raw_carrots"
                sub = 'Dadi: "Andaaz se 6-7 laal gaajar kaddookas karke..."'
                spoon = 0.0
                prog = (t - 6.0) / 8.0
            elif t < 22.0:
                stage = "ready" if t >= 17.5 else "almost"
                sub = 'Dadi: "Jab paani sookh jaaye aur rang chamak jaaye tab..."'
                spoon = 0.0
                prog = (t - 14.0) / 8.0
            elif t < 28.0:
                stage = "milk"
                sub = 'Dadi: "Tez aanch mat karna! Doodh dheere dheere pakao..."'
                spoon = 0.0
                prog = (t - 22.0) / 6.0
            else:
                stage = "garnish"
                sub = 'Dadi: "Ek chutki elaichi aur mutthi bhar pista upar se!"'
                spoon = 0.55 if t <= 30.5 else 0.0
                prog = (t - 28.0) / 4.0

            frame_img = _draw_kadhai_scene(stage, prog, subtitle=sub, spoon_fill=spoon)
            frame_img.save(frames_dir / f"frame_{idx:04d}.png")

        cmd = [
            "ffmpeg",
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(frames_dir / "frame_%04d.png"),
            "-f",
            "lavfi",
            "-i",
            "anoisesrc=color=pink:amplitude=0.04:duration=32,highpass=f=900,lowpass=f=3600",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(video_path),
        ]
        subprocess.run(cmd, capture_output=True, check=True)

        for f in frames_dir.glob("*.png"):
            f.unlink()
        frames_dir.rmdir()

    return {
        "video": video_path,
        "pan_too_watery": pan_watery,
        "pan_almost_ready": pan_almost,
        "pan_ready_for_milk": pan_ready,
    }
