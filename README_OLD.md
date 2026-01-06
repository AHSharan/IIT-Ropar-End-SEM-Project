# 🎬 Semantic Montage Engine

> AI-Powered Automated Video Editing Pipeline

**Transform raw videos into professional timelines automatically** using AI models for transcription, visual analysis, and intelligent sequencing.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Status: Production Ready](https://img.shields.io/badge/status-production%20ready-success.svg)](STATUS.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 🚀 Quick Start

```bash
# 1. Setup (automated - one time only)
.\setup.ps1          # Windows
./setup.sh           # Linux/macOS

# 2. Activate environment
.\activate.ps1       # Windows
source .venv/bin/activate  # Linux/macOS

# 3. Process your videos
python src/main.py --input ./videos --script ./script.txt

# 4. Import output to DaVinci Resolve
# File → Import → Timeline → Select: .AiEditor/project_timeline.fcpxml
```

**Full documentation**: See [INSTALLATION.md](INSTALLATION.md) for detailed setup

## ✨ Features

- 🎥 **Video Ingestion**: Automatic scanning and processing of video folders
- 🎵 **Audio Extraction**: High-quality WAV extraction using FFmpeg
- 🗣️ **AI Transcription**: Word-level timestamps with OpenAI Whisper
- �️ **Visual Analysis**: Qwen2-VL semantic tagging (objects, people, activities, mood)
- 🔗 **Audio-Visual Merge**: Zero data loss timeline with complete metadata
- 🗜️ **Smart Compression**: 97% size reduction for efficient LLM processing
- 🤖 **LLM Summarization**: DeepSeek-R1 video summaries with A-roll/B-roll classification
- 📝 **Script Processing**: LLM-based script condensing and structuring
- 🎬 **Video Sequencing**: Intelligent EDL generation matching videos to script
- 📤 **XML Export**: DaVinci Resolve FCPXML timeline generation
- 🔍 **Unique Tracking**: SHA256 file IDs for perfect relinking
- ⚡ **GPU Accelerated**: CUDA support for fast processing
- 🌍 **Multi-language**: Auto-detection and manual language selection (en/hi/te)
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
│       ├── step1_ingestion.py          # Video ingestion & audio extraction
│       ├── step2_transcription.py      # Whisper transcription
│       ├── step3_visual_tagging.py     # Qwen2-VL visual analysis
│       ├── step4_merger.py             # Audio-visual timeline merge
│       ├── step4b_compressor.py        # Timeline compression
│       ├── step4c_llm_summarizer.py    # LLM video summaries
│       ├── step4d_transcript_extractor.py  # Dialogue extraction
│       ├── step4e_digest_creator.py    # Lightweight metadata
│       ├── script_processor.py         # Script condensing
│       ├── step5a_video_sequencer.py   # Video sequencing (v1)
│       ├── step5a_video_sequencer_v2.py # Video sequencing (v2)
│       └── step5b_xml_generator.py     # XML export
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

### Complete Pipeline (Videos → FCPXML)

```bash
# Full end-to-end pipeline with script
python src/main.py --input /path/to/videos --script /path/to/script.txt

# Full pipeline without script (auto-sequence videos)
python src/main.py --input /path/to/videos
```

### Individual Steps

```bash
# Step 1: Ingestion & Audio Extraction
python src/main.py --input /path/to/videos --step 1

# Step 2: Transcription
python src/main.py --input /path/to/videos --step 2

# Step 3: Visual Analysis (Qwen2-VL)
python src/main.py --input /path/to/videos --step 3
python src/main.py --input /path/to/videos --step 3 --phase 3a  # Frames only
python src/main.py --input /path/to/videos --step 3 --phase 3b  # VLM analysis only

# Step 4: Audio-Visual Merge
python src/main.py --input /path/to/videos --step 4

# Step 4b: Timeline Compression
python src/main.py --input /path/to/videos --step 4b

# Step 4c: LLM Video Summarization
python src/main.py --input /path/to/videos --step 4c

# Step 4d: Transcript Extraction
python src/main.py --input /path/to/videos --step 4d

# Step 4e: Digest Creation
python src/main.py --input /path/to/videos --step 4e

# Script Processing
python src/main.py --input /path/to/videos --script /path/to/script.txt --step script

# Step 5a: Video Sequencing
python src/main.py --input /path/to/videos --script /path/to/script.txt --step 5a

# Step 5b: XML Export
python src/main.py --input /path/to/videos --step 5b
```

### Advanced Options

```bash
# Use different Whisper model
python src/main.py --input /path/to/videos --whisper-model medium

# Use NVIDIA vision model (API-based)
python src/main.py --input /path/to/videos --step 3 --vision-model nvidia --nvidia-api-key YOUR_KEY

# Use different LLM model
python src/main.py --input /path/to/videos --step 4c --llm-model nvidia/llama-3.1-nemotron-70b-instruct

# Custom language pool for transcription
python src/main.py --input /path/to/videos --language-pool en,hi,te

# Verbose logging
python src/main.py --input /path/to/videos --verbose
```

## Pipeline Overview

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
