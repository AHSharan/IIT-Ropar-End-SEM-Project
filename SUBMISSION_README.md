# Semantic Montage Engine - IIT Ropar Submission

> AI-Powered Automated Video Editing Pipeline

## 🎯 Project Overview

**Semantic Montage Engine** automatically transforms raw video footage into professional, timeline-ready projects for video editing software. The system uses AI models to analyze, transcribe, sequence, and export videos with intelligent A-roll/B-roll classification.

### Key Innovation
- **Zero-touch video editing**: Raw videos → Professional timeline (FCPXML)
- **Multi-AI integration**: Whisper + Qwen2-VL + DeepSeek-R1
- **Token-optimized architecture**: 97% compression for efficient LLM processing
- **Production-ready**: Handles 30+ videos end-to-end

## ✨ Core Features

### 1. Multi-Language Transcription
- OpenAI Whisper integration (local, no API needed)
- Word-level timestamps
- Supports English, Hindi, Telugu

### 2. Visual Analysis
- Qwen2-VL-2B-Instruct for semantic understanding
- Rich scene descriptions (objects, people, activities, mood)
- Smart keyframe extraction with scene detection

### 3. Intelligent Video Sequencing
- DeepSeek-R1 LLM for script-to-video matching
- Automatic A-roll/B-roll classification
- Context-aware video ordering

### 4. Professional Export
- DaVinci Resolve FCPXML output
- Frame-accurate timelines
- Ready for import into professional NLE software

## 🏗️ System Architecture

```
Raw Videos + Script
      ↓
[Step 1] Audio Extraction (FFmpeg)
      ↓
[Step 2] Transcription (Whisper)
      ↓
[Step 3] Visual Analysis (Qwen2-VL)
      ↓
[Step 4] Timeline Merge
      ↓
[Step 4b-4e] Compression & Optimization
      ↓
[Step 5a] LLM Video Sequencing (DeepSeek-R1)
      ↓
[Step 5b] FCPXML Export
      ↓
Professional Timeline (Import to DaVinci Resolve)
```

## 📊 Technical Highlights

### Token Optimization Strategy
Progressive compression for efficient LLM processing:
- **Step 4**: 35 KB (full metadata, zero data loss)
- **Step 4b**: 7 KB (80% reduction)
- **Step 4c**: 2-3 KB (94% reduction)
- **Step 4e**: 1-2 KB (97% reduction)

This enables batch processing of 10-15 videos in a single LLM call.

### AI Models Used
1. **OpenAI Whisper** (base model): Speech-to-text with word-level timestamps
2. **Qwen2-VL-2B-Instruct**: Vision-language model for scene understanding
3. **DeepSeek-R1** (via NVIDIA API): Reasoning LLM for video classification and sequencing

## 🚀 Quick Start

### Installation
```bash
# 1. Clone repository
git clone <repository_url>
cd AiEditor

# 2. Setup (automated)
.\setup.ps1

# 3. Activate environment
.\activate.ps1
```

### Usage
```bash
# Process videos end-to-end
python src/main.py --input ./videos --script ./script.txt

# Output: .AiEditor/project_timeline.fcpxml
```

### Import to DaVinci Resolve
```
File → Import → Timeline → Select: project_timeline.fcpxml
```

## 📁 Project Structure

```
AiEditor/
├── src/
│   ├── main.py                     # CLI entry point
│   ├── config.py                   # Configuration
│   ├── pipeline/
│   │   ├── step1_ingestion.py      # Audio extraction
│   │   ├── step2_transcription.py  # Whisper transcription
│   │   ├── step3_visual_tagging.py # Qwen2-VL analysis
│   │   ├── step4_merger.py         # Timeline merge
│   │   ├── step4b_compressor.py    # Compression
│   │   ├── step4c_llm_summarizer.py # LLM summaries
│   │   ├── step4d_transcript_extractor.py
│   │   ├── step4e_digest_creator.py
│   │   ├── script_processor.py     # Script condensing
│   │   ├── step5a_video_sequencer.py # Video sequencing
│   │   └── step5b_xml_generator.py # FCPXML export
│   ├── utils/                      # Utilities
│   └── vision/                     # Vision models
├── requirements.txt                # Dependencies
├── setup.ps1                       # Automated setup
└── README.md                       # Documentation
```

## 🎓 Use Cases

1. **Vlog Automation**: Auto-sequence talking-head shots with B-roll
2. **Educational Content**: Match lecture recordings to script
3. **Multi-language Content**: Handle code-switching videos
4. **Documentary Editing**: Organize hours of footage automatically

## 📈 Performance

### Processing Time (36 videos, ~30 min total duration)
- **Steps 1-2**: 5-10 min (Whisper transcription)
- **Step 3**: 20-30 min (Qwen2-VL visual analysis)
- **Steps 4-5b**: 2-3 min (Compression, LLM, export)
- **Total**: ~40-50 minutes

### Hardware Requirements
**Minimum**:
- 16 GB RAM
- 50 GB disk space
- CPU-only mode available

**Recommended**:
- NVIDIA GPU with 6+ GB VRAM (RTX 3060 or better)
- 16 GB RAM
- CUDA 11.8+
- SSD storage

## 🔬 Innovation & Research Contributions

### 1. Token-Optimized Architecture
Novel multi-stage compression strategy that reduces metadata by 97% while preserving full information retrieval capability. Enables batch LLM processing of videos that would otherwise exceed context limits.

### 2. Visual-Primary Timeline Merge
Unlike traditional audio-driven editing, our system uses keyframe-based timelines with speech overlay, better representing visual narrative flow.

### 3. Context-Aware Video Classification
Two-stage A-roll/B-roll classification: individual assessment (Step 4c) followed by context-aware refinement (Step 5a) based on script requirements.

### 4. Zero Data Loss Pipeline
Complete metadata preserved in Step 4 (source of truth), with lossy compressions only for LLM optimization. Enables detail retrieval when needed.

## 🛠️ Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Audio Processing | FFmpeg | Extraction, metadata |
| Transcription | OpenAI Whisper | Multi-language speech-to-text |
| Vision | Qwen2-VL-2B-Instruct | Scene understanding |
| LLM | DeepSeek-R1 (NVIDIA API) | Summarization, sequencing |
| Framework | PyTorch, OpenCV | Deep learning, video processing |
| CLI | Click, Rich | Interface, progress bars |
| Config | Pydantic | Type-safe validation |

## 📝 Sample Output

### Input
- 36 raw video clips (.mp4)
- Script file (.txt)

### Processing
- Automatic transcription (3 languages)
- Visual analysis (objects, people, activities)
- Script-to-video matching
- A-roll/B-roll classification
- Timeline generation

### Output
- **project_timeline.fcpxml**: Professional timeline
- **edit_decision_list.json**: Video sequence metadata
- **Complete metadata**: All processing outputs preserved

## 🎯 Future Enhancements

- **Step 6**: B-roll matching with CLIP similarity
- **Step 7**: Music integration with auto-ducking
- **Step 8**: Audio cleanup and normalization
- **Step 9**: Automatic color grading
- **Step 10**: Multi-format export

## 📄 License

MIT License - See LICENSE file for details

## 👥 Team

[Your Name/Team Information]

## 📞 Contact

[Your Contact Information]

---

**Submission Date**: January 2026  
**Institution**: IIT Ropar  
**Status**: Production-Ready (Steps 1-5b Complete)
