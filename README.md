# Andaaz Se — Dadi's Kitchen Wisdom, Visualized

Turn family cooking recordings (*"thoda sa ghee, jab rang badal jaaye tab doodh"*) into beginner-proof, visually grounded recipes using **Amazon S3**, **Amazon Transcribe**, **Strands Agents** (with **Amazon Bedrock** multimodal vision), and **`ffmpeg`** frame/clip alignment.

## Features
- **`"Thoda Sa"` Visual Calibration**: Flags vague Hinglish quantities in the transcript, aligns them to exact video timestamps, and inspects the video frames to estimate real measurements (`~1.5 tbsp ghee`) with clickable frame proof.
- **Sensory Checkpoints & `"Am I There Yet?"` Pan Check**: Captures target-state frames (e.g., *how the carrots should look before adding milk*) and compares a beginner's uploaded pan photo side-by-side against Dadi's target frame.
- **Dadi Mode ↔ First-Timer Mode**: Toggle between Dadi's warm Hinglish commentary + looping 5-second motion clips and beginner-friendly exact instructions, plus **"Dadi's Guardrails"** warnings and serving-size scaling.
- **Dual-Mode Execution**: Runs out-of-the-box with a real `ffmpeg`-processed *Gajar ka Halwa* sample + local multimodal/heuristic fallback, and automatically upgrades to live **AWS S3 + Transcribe + Bedrock (Strands Agents)** when AWS credentials are configured.

## Quick Start

### 1. Backend (FastAPI + Strands Agents + ffmpeg)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8010
```

### 2. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
