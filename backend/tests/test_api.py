import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app


def test_health_and_demo_pipeline():
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["status"] == "ok"
        assert h_json["ffmpeg_available"] is True
        assert h_json["strands_available"] is True

        samples = client.get("/api/demo/samples")
        assert samples.status_code == 200
        s_json = samples.json()
        assert s_json["assets_ready"] is True
        assert len(s_json["pan_samples"]) == 3

        analyze = client.post("/api/recipes/analyze", data={"use_demo": "true"})
        assert analyze.status_code == 200
        r_json = analyze.json()
        assert r_json["title"] == "Dadi's Winter Gajar Ka Halwa"
        assert len(r_json["ingredients"]) == 6
        assert len(r_json["steps"]) == 5
        assert len(r_json["agent_trace"]) == 4

        target_frame_url = r_json["steps"][2]["target_frame_url"]

        # Verify all 3 pan check states behave distinctly
        watery = client.post(
            "/api/pan-check",
            data={"sample_key": "pan_too_watery", "target_frame_url": target_frame_url},
        )
        assert watery.status_code == 200
        assert watery.json()["status"] == "too_early"

        almost = client.post(
            "/api/pan-check",
            data={"sample_key": "pan_almost_ready", "target_frame_url": target_frame_url},
        )
        assert almost.status_code == 200
        assert almost.json()["status"] == "almost"

        ready = client.post(
            "/api/pan-check",
            data={"sample_key": "pan_ready_for_milk", "target_frame_url": target_frame_url},
        )
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"

        # Verify custom video upload + Hinglish cue parser
        demo_vid = Path(__file__).resolve().parent.parent / "media" / "demo" / "demo_gajar_halwa.mp4"
        with demo_vid.open("rb") as vf:
            custom = client.post(
                "/api/recipes/analyze",
                data={
                    "use_demo": "false",
                    "hinglish_notes": "thoda sa desi ghee daalo, jab rang badal jaaye tab doodh, tez aanch mat karna, ek chutki elaichi",
                },
                files={"video": ("dadi_clip.mp4", vf, "video/mp4")},
            )
        assert custom.status_code == 200
        c_json = custom.json()
        assert len(c_json["cues"]) >= 3
        assert any("thoda sa" in c["spoken_phrase"] for c in c_json["cues"])

        # Verify Dadi Voice enrollment (using a generated short WAV via ffmpeg) without polluting live profiles
        import shutil
        import subprocess
        voices_dir = Path(__file__).resolve().parent.parent / "media" / "voices"
        profiles_file = voices_dir / "profiles.json"
        backup_profiles = profiles_file.read_text(encoding="utf-8") if profiles_file.exists() else None
        sample_wav = Path(__file__).resolve().parent.parent / "media" / "demo" / "test_voice.wav"
        try:
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=240:duration=2",
                    str(sample_wav),
                ],
                capture_output=True,
                check=True,
            )
            with sample_wav.open("rb") as af:
                enroll = client.post(
                    "/api/dadi-voice/enroll",
                    data={"display_name": "Nani Ji"},
                    files={"audio": ("dadi_voice.wav", af, "audio/wav")},
                )
            assert enroll.status_code == 200
            e_json = enroll.json()
            assert e_json["display_name"] == "Nani Ji"
            assert e_json["duration_sec"] >= 1.5
            voice_id = e_json["voice_profile_id"]

            v_status = client.get("/api/dadi-voice/status")
            assert v_status.status_code == 200
            assert v_status.json()["enrolled"] is True

            # Verify standalone Ask Dadi symptom rescue + multi-turn progression
            rescue = client.post(
                "/api/dadi-assist",
                data={
                    "dish_name": "Gajar ka Halwa",
                    "user_status_note": "Milk looks like it's splitting",
                    "sample_key": "pan_almost_ready",
                    "voice_profile_id": voice_id,
                },
            )
            assert rescue.status_code == 200
            res_json = rescue.json()
            assert res_json["status"] == "rescue_needed"
            assert res_json["flame_setting"] == "simmer_low"
            assert len(res_json["immediate_actions"]) >= 2
            assert "ghabrao" in res_json["dadi_message"].lower()
            sess_id = res_json["session_id"]

            # Turn 2 in same session: progression check
            turn2 = client.post(
                "/api/dadi-assist",
                data={
                    "session_id": sess_id,
                    "dish_name": "Gajar ka Halwa",
                    "sample_key": "pan_ready_for_milk",
                    "voice_profile_id": voice_id,
                },
            )
            assert turn2.status_code == 200
            t2_json = turn2.json()
            assert t2_json["check_number"] == 2
            assert t2_json["status"] == "ready"
            assert t2_json["progression_note"] is not None
        finally:
            if sample_wav.exists():
                sample_wav.unlink()
            if backup_profiles is not None:
                profiles_file.write_text(backup_profiles, encoding="utf-8")
            elif profiles_file.exists():
                profiles_file.unlink()
            for tmp_file in voices_dir.glob("*_sample.mp3"):
                if backup_profiles is None or tmp_file.name not in backup_profiles:
                    tmp_file.unlink()
            for tmp_raw in voices_dir.glob("raw_*"):
                tmp_raw.unlink()


if __name__ == "__main__":
    test_health_and_demo_pipeline()
    print("ALL_BACKEND_CHECKS_PASSED")
