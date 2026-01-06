# 🎬 Semantic Montage Engine

> **Multi-Modal AI Video Editing Pipeline with Adaptive LLM Orchestration**

Automated video-to-timeline system leveraging state-of-the-art vision-language models (VLMs), speech recognition, and large language models (LLMs) for semantic understanding and intelligent sequencing. Supports multi-provider LLM backends (NVIDIA AI, OpenAI, local models) with unified API interface.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Status: Production Ready](https://img.shields.io/badge/status-production%20ready-success.svg)](STATUS.md)

---

## 🚀 Quick Start

```bash
# 1. Setup (one-time)
.\setup.ps1          # Windows
./setup.sh           # Linux/macOS

# 2. Activate environment
.\activate.ps1       # Windows  
source .venv/bin/activate  # Linux/macOS

# 3. Process videos
python src/main.py --input ./videos --script ./script.txt

# 4. Import to DaVinci Resolve
# File → Import → Timeline → Select: .AiEditor/project_timeline.fcpxml
```

📖 **Full Installation Guide**: [INSTALLATION.md](INSTALLATION.md)

---

## ✨ What It Does

**Input**: Raw video files (.mp4, .mov, .avi) + Optional script  
**Output**: Professional FCPXML timeline ready for DaVinci Resolve

### Key Features
- 🗣️ **Multi-Language ASR** (Whisper: English, Hindi, Telugu with word-level timestamps)
- 👁️ **Vision-Language Analysis** (Qwen2-VL-2B: Semantic scene understanding, object detection, activity recognition)
- 🤖 **Multi-Provider LLM Support** (NVIDIA AI Endpoints, OpenAI API, local inference)
- 🧠 **Advanced Video Sequencing** (DeepSeek-R1 reasoning model for context-aware ordering)
- 🎬 **Dual-Stage Roll Classification** (Per-video + contextual A-roll/B-roll assignment)
- ⚡ **GPU-Optimized Pipeline** (CUDA 11.8+, mixed-precision inference)
- 🔄 **Progressive Token Compression** (97% metadata reduction: 35KB → 1-2KB)
- 📤 **Frame-Accurate Timeline Export** (FCPXML with timecode precision)

---

## 🏗️ Pipeline Architecture

```
Raw Videos + Script
      ↓
[Step 1] Audio Demuxing → FFmpeg (multi-format support)
      ↓
[Step 2] ASR Pipeline → OpenAI Whisper (word-level alignment)
      ↓
[Step 3] VLM Analysis → Qwen2-VL-2B (semantic embeddings)
      ↓
[Step 4] Temporal Fusion → Audio-visual timeline merge (source of truth)
      ↓
[Step 4b] Lossless Compression → Timeline reduction
      ↓
[Step 4c] LLM Summarization → DeepSeek-R1 (per-video narrative analysis)
      ↓
[Step 4d] Transcript Extraction → Dialogue-only filtering
      ↓
[Step 4e] Digest Generation → Ultra-compressed metadata (LLM-optimized)
      ↓
[Step 5a] LLM Sequencing → Context-aware video ordering via reasoning model
      ↓
[Step 5b] Timeline Synthesis → FCPXML generation (frame-accurate)
      ↓
project_timeline.fcpxml (DaVinci Resolve-compatible)
```

📖 **Detailed Architecture**: [PIPELINE.md](PIPELINE.md) | [ARCHITECTURE.md](ARCHITECTURE.md)

---

## 📊 AI Models & API Support

| Component | Model | Provider | Deployment | Parameters |
|-----------|-------|----------|------------|------------|
| **ASR** | Whisper (base/medium) | OpenAI | Local CPU/GPU | 74M-769M params |
| **VLM** | Qwen2-VL-2B-Instruct | Alibaba Cloud | Local GPU (6GB VRAM) | 2B params, vision encoder |
| **LLM (Primary)** | DeepSeek-R1 | DeepSeek | NVIDIA AI Endpoints | 671B params, reasoning model |
| **LLM (Alt)** | GPT-4o / GPT-4o-mini | OpenAI | API (configurable) | Optional drop-in replacement |
| **LLM (Alt)** | Llama 3.x / Mistral | Meta/Mistral | Local Ollama/vLLM | Optional local inference |

### Multi-LLM Architecture
```python
# Unified OpenAI-compatible client supports:
- NVIDIA AI Endpoints (default: DeepSeek-R1, Llama models)
- OpenAI API (GPT-4o, GPT-4o-mini, GPT-3.5-turbo)
- Local inference servers (Ollama, vLLM, text-generation-webui)
- Custom endpoints (any OpenAI-compatible API)

# Switch providers via configuration:
--llm-model deepseek-ai/DeepSeek-R1       # NVIDIA
--llm-model gpt-4o                         # OpenAI
--llm-model llama3.2:8b                    # Local Ollama
```

---

## 💻 Usage Examples

### Basic Usage
```bash
# Full pipeline with script
python src/main.py --input ./videos --script ./script.txt

# Without script (auto-sequence)
python src/main.py --input ./videos
```

### Individual Steps
```bash
# Run specific steps
python src/main.py --input ./videos --step 1    # Audio extraction
python src/main.py --input ./videos --step 2    # Transcription
python src/main.py --input ./videos --step 3    # Visual analysis
python src/main.py --input ./videos --step 4c   # LLM summaries
python src/main.py --input ./videos --step 5a   # Sequencing
python src/main.py --input ./videos --step 5b   # Export XML
```

### Advanced Options
```bash
# Different Whisper model (base/small/medium/large)
python src/main.py --input ./videos --whisper-model medium

# Switch LLM provider (NVIDIA/OpenAI/local)
python src/main.py --input ./videos --llm-model gpt-4o --nvidia-api-key "sk-..."

# Force ASR language (en/hi/te/auto)
python src/main.py --input ./videos --language en

# CPU-only mode (no CUDA)
python src/main.py --input ./videos --device cpu

# GPU selection for multi-GPU systems
CUDA_VISIBLE_DEVICES=0 python src/main.py --input ./videos

# Vision model selection
python src/main.py --input ./videos --vision-model qwen2vl  # or clip

# Verbose logging with debug output
python src/main.py --input ./videos --verbose
```

---

## 📁 Output Structure

```
your_videos/
├── .AiEditor/
│   ├── audio/                          # Extracted audio
│   ├── transcriptions/                 # Whisper outputs
│   ├── visual_tags/                    # Qwen2-VL analysis
│   ├── final_metadata/                 # Complete timeline (35KB)
│   ├── llm_summaries/                  # Video summaries (2-3KB)
│   ├── digest_metadata/                # Ultra-light (1-2KB)
│   ├── edl/edit_decision_list.json    # Sequence metadata
│   └── project_timeline.fcpxml        # ← IMPORT THIS
└── [your original videos - untouched]
```

---

## 🎓 Use Cases

1. **Vlog Automation** - Auto-sequence talking-head + B-roll
2. **Educational Content** - Match lectures to script
3. **Documentary Editing** - Organize hours of footage
4. **Multi-language Videos** - Handle code-switching content

---

## 📈 Performance

**Processing Time** (36 videos, ~30 min total duration):
- Steps 1-2: 5-10 min (transcription)
- Step 3: 20-30 min (visual analysis) ← slowest
- Steps 4-5b: 2-3 min (compression, LLM, export)
- **Total**: ~40-50 minutes

**Hardware Recommended**:
- NVIDIA GPU with 6+ GB VRAM (RTX 3060 or better)
- 16 GB RAM
- 50 GB disk space
- CUDA 11.8+

**CPU-only mode available** (2-3x slower)

---

## 🔬 Technical Innovation

### 1. Hierarchical Token Compression Architecture
**Problem**: LLMs have context limits (32K-128K tokens), raw metadata exceeds this.
**Solution**: Multi-stage lossy compression with semantic preservation:
- **Step 4**: Full timeline (35KB/video, 100% fidelity) → Source of truth
- **Step 4b**: Lossless compression (7KB, remove duplicates)
- **Step 4c**: LLM summarization (2-3KB, narrative extraction)
- **Step 4e**: Ultra-digest (1-2KB, keywords + durations)
- **Result**: 10-15 videos fit in single LLM context window (97% reduction)

### 2. Visual-Primary Timeline Architecture
**Paradigm Shift**: Traditional NLEs are audio-waveform-driven. We use keyframe semantic embeddings as primary timeline, with speech as metadata overlay. Enables vision-first sequencing decisions.

### 3. Dual-Stage Contextual Roll Classification
**Stage 1 (Step 4c)**: Per-video analysis → Initial A-roll/B-roll/mixed classification  
**Stage 2 (Step 5a)**: Cross-video context → Script-aware refinement during sequencing  
**Result**: Context-aware track assignment (e.g., B-roll video becomes A-roll if script matches)

### 4. Zero-Data-Loss Compression Pipeline
Full metadata preserved at Step 4 (source of truth). All downstream compressions (4b-4e) are non-destructive transformations for LLM optimization. Original timeline always available for reconstruction.

### 5. Multi-Provider LLM Abstraction Layer
OpenAI-compatible client wrapper enables seamless switching between:
- Cloud APIs (NVIDIA AI, OpenAI, Anthropic)
- Local inference (Ollama, vLLM, text-generation-webui)
- Custom endpoints (any OpenAI-compatible server)
Single codebase, zero vendor lock-in.

---

## 🛠️ Technology Stack

**Core Frameworks**:
- Python 3.8+ (type hints, async I/O)
- PyTorch 2.x (CUDA 11.8+, mixed-precision inference)
- OpenCV 4.x (video I/O, frame extraction)
- FFmpeg (libav: audio demuxing, format conversion)

**AI/ML Stack**:
- Transformers (Hugging Face: model loading, tokenization)
- Whisper (OpenAI: multilingual ASR with forced alignment)
- Qwen2-VL-2B (Alibaba: vision-language model, BFloat16)
- OpenAI Client (unified LLM interface: NVIDIA/OpenAI/local)

**Infrastructure**:
- Click (CLI framework with decorators)
- Rich (TUI: progress bars, syntax highlighting, tables)
- Pydantic V2 (data validation, settings management)
- JSON Schema (structured LLM outputs)

**Deployment**:
- CUDA Toolkit 11.8+ (GPU acceleration)
- cuDNN 8.x (optimized neural network primitives)
- Virtual environments (venv: isolated dependencies)

---

## 📚 Documentation

- [INSTALLATION.md](INSTALLATION.md) - Detailed setup guide
- [PIPELINE.md](PIPELINE.md) - Technical architecture
- [ARCHITECTURE.md](ARCHITECTURE.md) - Visual diagrams
- [STATUS.md](STATUS.md) - Implementation status
- [SUBMISSION_README.md](SUBMISSION_README.md) - Academic submission details

---

## 🚧 Future Enhancements

- **Step 6**: B-roll matching (keyword + CLIP similarity)
- **Step 7**: Music integration (auto-ducking)
- **Step 8**: Audio cleanup (normalization, noise reduction)
- **Step 9**: Color grading (automatic corrections)
- **Step 10**: Multi-format export

---

## 📄 License

MIT License - See LICENSE file

---

## 🎯 Project Status

✅ **Production Ready** (Steps 1-5b Complete)  
🚀 **Tested** on 30+ video projects  
📦 **Submission Ready** for IIT Ropar

---

**Built for**: IIT Ropar Submission  
**Date**: January 2026  
**Status**: Complete end-to-end pipeline
