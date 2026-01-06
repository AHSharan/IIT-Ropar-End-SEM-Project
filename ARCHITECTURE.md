# 🏗️ Architecture Overview - Semantic Montage Engine

## System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         INPUT LAYER                                      │
│  📁 Video Files (.mp4, .mov, .avi) + 📝 Optional Script (.txt)         │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    EXTRACTION LAYER (Steps 1-2)                          │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 1: Ingestion         │  Technology: FFmpeg                        │
│  - Extract audio (WAV)     │  Output: audio/*.wav                       │
│  - Generate file_id        │          metadata/*.json                   │
│  - Extract metadata        │                                             │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 2: Transcription     │  Technology: OpenAI Whisper                │
│  - Word-level timestamps   │  Output: transcriptions/*.json             │
│  - Multi-language (en/hi/te) │  Size: 2-10 KB per video                │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    ANALYSIS LAYER (Step 3)                               │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 3: Visual Analysis   │  Technology: Qwen2-VL-2B-Instruct         │
│  Phase 3a: Extract frames  │  - HSV+Bhattacharyya scene detection      │
│  Phase 3b: VLM analysis    │  - Parallel processing (2-3 workers)      │
│  - Objects, people, mood   │  - Context-aware prompts                   │
│  - Activities, camera      │  Output: visual_tags/*.json                │
│  - Scene understanding     │  Size: 5-20 KB per video                   │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                  INTEGRATION LAYER (Step 4)                              │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 4: Audio-Visual Merge │  Technology: Rule-based                   │
│  - Visual-primary timeline  │  Output: final_metadata/*_merged.json     │
│  - Zero data loss          │  Size: ~35 KB per video                    │
│  - Full metadata preserved │                                             │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                 OPTIMIZATION LAYER (Steps 4b-4e)                         │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 4b: Compression      │  Technology: Fuzzy segmentation            │
│  - 25 keyframes → 6-8 seg  │  Output: compressed_metadata/*.json        │
│  - 80% size reduction      │  Size: ~7 KB per video                     │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 4c: LLM Summary      │  Technology: DeepSeek-R1 (NVIDIA API)     │
│  - A-roll/B-roll classify  │  Output: llm_summaries/*_summary.json      │
│  - Narrative descriptions  │  Size: ~2-3 KB per video                   │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 4d: Transcripts      │  Technology: Rule-based extraction         │
│  - Dialogue extraction     │  Output: transcripts/*_transcript.json     │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 4e: Digests          │  Technology: Rule-based compression        │
│  - Ultra-light metadata    │  Output: digest_metadata/*_digest.json     │
│  - 95% size reduction      │  Size: ~1-2 KB per video                   │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                  INTELLIGENCE LAYER (Script + Step 5a)                   │
├─────────────────────────────────────────────────────────────────────────┤
│  Script Processor          │  Technology: DeepSeek-R1 (NVIDIA API)     │
│  - Condense script         │  Output: script/processed_script.json      │
│  - Structure narrative     │                                             │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 5a: Video Sequencer  │  Technology: DeepSeek-R1 (NVIDIA API)     │
│  - Match videos to script  │  Two versions available:                   │
│  - Generate EDL            │  - v1: Uses Step 4c summaries              │
│  - Assign A/B-roll tracks  │  - v2: Uses Step 4e digests (batch)        │
│  - Scene ordering          │  Output: edl/edit_decision_list.json       │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      EXPORT LAYER (Step 5b)                              │
├─────────────────────────────────────────────────────────────────────────┤
│  Step 5b: XML Generator    │  Technology: Rule-based                    │
│  - Convert EDL → FCPXML    │  Output: project_timeline.fcpxml           │
│  - Frame-accurate timeline │  Ready for: DaVinci Resolve                │
│  - Track assignments       │              Premiere Pro (compatible)     │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         OUTPUT LAYER                                     │
│  📤 project_timeline.fcpxml (Import into NLE Software)                  │
└─────────────────────────────────────────────────────────────────────────┘
```

## Data Flow & Size Optimization

```
Raw Video (100+ MB)
    ↓
Step 1: Audio (5-10 MB) + Metadata (1-2 KB)
    ↓
Step 2: Transcription (2-10 KB)
    ↓
Step 3: Visual Tags (5-20 KB)
    ↓
Step 4: Merged Timeline (35 KB) ← Source of Truth
    ↓
Step 4b: Compressed (7 KB, 80% reduction)
    ↓
Step 4c: LLM Summary (2-3 KB, 94% reduction)
    ↓
Step 4e: Digest (1-2 KB, 97% reduction) ← LLM Optimized
    ↓
Step 5a: EDL (5-15 KB)
    ↓
Step 5b: FCPXML (20-50 KB)
```

## Technology Stack

| Layer | Component | Technology | Purpose |
|-------|-----------|------------|---------|
| **Input** | Video Processing | FFmpeg | Audio extraction, metadata |
| **Transcription** | Speech-to-Text | OpenAI Whisper | Multi-language transcription |
| **Vision** | Scene Understanding | Qwen2-VL-2B-Instruct | Visual semantic analysis |
| **LLM** | Intelligence | DeepSeek-R1 (NVIDIA API) | Summarization, sequencing |
| **Framework** | CLI | Click | Command-line interface |
| **UI** | Progress | Rich | Beautiful terminal output |
| **Config** | Validation | Pydantic | Type-safe configuration |
| **Compute** | Acceleration | CUDA/PyTorch | GPU-accelerated processing |

## Modular Design Principles

### 1. Independence
- Each step loads previous results from JSON
- Can run any step independently (with prerequisites)
- No tight coupling between components

### 2. Data Preservation
- **Step 4** preserves complete metadata (source of truth)
- Compressed versions (4b, 4c, 4e) for LLM efficiency
- Original data always accessible for detail retrieval

### 3. Token Optimization
- Progressive compression: 35KB → 7KB → 2-3KB → 1-2KB
- Enables batch processing (10-15 videos in single LLM call)
- Reduces API costs and response times

### 4. Resumability
- Skip already-processed files
- Output files checked before reprocessing
- Efficient for large video collections

### 5. Parallel Processing
- Step 3b: 2-3 parallel workers for VLM analysis
- Async operations where possible
- 2-3x speedup over sequential processing

## API Integration

### NVIDIA API (OpenAI-compatible)
```python
from openai import OpenAI

client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key="YOUR_NVIDIA_API_KEY"
)

# Used in:
# - Step 4c (LLM Summarization)
# - Script Processor
# - Step 5a (Video Sequencing)
```

### Models Available
- **deepseek-ai/deepseek-r1** (default): Excellent reasoning, efficient
- **nvidia/llama-3.1-nemotron-70b-instruct**: High quality, slower
- **nvidia/llama-3.2-90b-vision**: Vision + language (future)

## Output Folder Structure

```
video_folder/
├── .AiEditor/                      # Non-destructive output
│   ├── audio/                     # Extracted audio (Step 1)
│   ├── metadata/                  # Basic metadata (Step 1)
│   ├── transcriptions/            # Transcripts (Step 2)
│   ├── visual_tags/               # Visual analysis (Step 3)
│   ├── final_metadata/            # Merged timeline (Step 4)
│   ├── compressed_metadata/       # Compressed (Step 4b)
│   ├── llm_summaries/             # LLM summaries (Step 4c)
│   ├── transcripts/               # Dialogue text (Step 4d)
│   ├── digest_metadata/           # Ultra-light (Step 4e)
│   ├── script/                    # Processed script
│   ├── edl/                       # Edit decision list (Step 5a)
│   └── project_timeline.fcpxml   # Final XML (Step 5b)
└── [original videos unchanged]
```

## Performance Characteristics

| Step | Processing Time | GPU Required | API Calls |
|------|-----------------|--------------|-----------|
| 1 | ~30 sec/video | No | 0 |
| 2 | ~1-5 min/video | Optional (10x faster) | 0 |
| 3 | ~10-30 min/36 videos | Yes (Qwen2-VL) | 0 |
| 4 | ~1 sec/video | No | 0 |
| 4b | <1 sec/video | No | 0 |
| 4c | ~5-10 sec/video | No | 1 per video |
| 4d | <1 sec/video | No | 0 |
| 4e | <1 sec/video | No | 0 |
| Script | ~10-20 sec | No | 1 total |
| 5a | ~30-60 sec | No | 1-3 (batches) |
| 5b | ~5 sec | No | 0 |

**Total for 36 videos**: ~45-90 minutes (dominated by Step 3)

## Future Enhancements (Steps 6-10)

- **Step 6**: B-roll matching (keyword search + CLIP similarity)
- **Step 7**: Music integration (mood detection + audio ducking)
- **Step 8**: Audio cleanup (silence trimming + normalization)
- **Step 9**: Color grading (brightness/contrast corrections)
- **Step 10**: Final polish and optimization

---

**Last Updated**: January 6, 2026
