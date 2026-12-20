# Andaaz Se 
Turn family cooking recordings  into beginner-proof, visually grounded recipes using **Amazon S3**, **Amazon Transcribe**, **Strands Agents** (with **Amazon Bedrock** multimodal vision), and **`ffmpeg`** frame/clip alignment.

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
