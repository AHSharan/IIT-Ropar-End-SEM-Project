# 🎬 Semantic Montage Engine

> AI-Driven Video Automation Pipeline for Professional Video Editing

Transform raw footage into professional, NLE-ready projects with automated transcription, visual tagging, and intelligent metadata generation.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Status: Phase 1 Complete](https://img.shields.io/badge/status-phase%201%20complete-success.svg)](STATUS.md)

## 🚀 Quick Start

```powershell
# 1. Setup (first time only)
.\setup.ps1

# 2. Activate environment
.\activate.ps1

# 3. Process your videos
python src/main.py --input C:\Videos\MyProject --script C:\Videos\script.txt
```

## ✨ Features

- 🎥 **Video Ingestion**: Automatic scanning and processing of video folders
- 🎵 **Audio Extraction**: High-quality WAV extraction using FFmpeg
- 🗣️ **AI Transcription**: Word-level timestamps with OpenAI Whisper
- 🔍 **Unique Tracking**: SHA256 file IDs for perfect relinking
- 📊 **Rich Metadata**: Comprehensive JSON metadata for each clip
- ⚡ **GPU Accelerated**: CUDA support for fast processing
- 🌍 **Multi-language**: Auto-detection and manual language selection
- 📈 **Progress Tracking**: Beautiful CLI with real-time progress bars

## Project Structure

```
AiEditor/
├── src/
│   ├── __init__.py
│   ├── main.py                 # CLI entry point
│   ├── config.py               # Configuration management
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── file_utils.py       # File operations
│   │   ├── hash_utils.py       # Hash generation
│   │   └── logger.py           # Logging utilities
│   └── pipeline/
│       ├── __init__.py
│       ├── step1_ingestion.py  # Video ingestion & audio extraction
│       └── step2_transcription.py  # Whisper transcription
├── requirements.txt
├── .gitignore
└── README.md
```

## Setup

### 1. Create Virtual Environment

```bash
python -m venv venv
```

### 2. Activate Virtual Environment

**Windows (PowerShell):**
```powershell
.\venv\Scripts\Activate.ps1
```

**Windows (CMD):**
```cmd
venv\Scripts\activate.bat
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

## Usage

### Phase One - Steps 1 & 2

```bash
# Run full pipeline (Step 1 + Step 2)
python src/main.py --input /path/to/video/folder --script /path/to/script.txt

# Run only Step 1 (Ingestion & Audio Extraction)
python src/main.py --input /path/to/video/folder --script /path/to/script.txt --step 1

# Run only Step 2 (Transcription)
python src/main.py --input /path/to/video/folder --step 2
```

## Features

### Step 1: Ingestion and Data Processing
- Scans video folder for .mp4 files
- Extracts audio to .wav format using FFmpeg
- Generates unique file_id (SHA256 hash) for each video
- Flattens and processes script file

### Step 2: Transcription
- Uses Whisper (local) for audio transcription
- Generates word-level timestamps
- Creates JSON metadata for each video
- Placeholder for visual tagging (Step 3)

## Requirements

- Python 3.8+
- FFmpeg (for audio extraction)
- CUDA-capable GPU (recommended for Whisper)
