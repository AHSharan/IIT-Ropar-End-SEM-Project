# Step 3 Vision Model Architecture

## Overall Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    Step 3: Visual Tagging                   │
└─────────────────────────────────────────────────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │                   │
         ┌──────────▼──────────┐ ┌─────▼────────────┐
         │   Phase 3a:         │ │   Phase 3b:      │
         │   Frame Extraction  │ │   VLM Analysis   │
         └──────────┬──────────┘ └─────┬────────────┘
                    │                   │
              Keyframes              Vision Model
              (JPEG files)            Selection
                    │                   │
                    │         ┌─────────┴─────────┐
                    │         │                   │
                    │    ┌────▼─────┐      ┌─────▼─────┐
                    │    │ Qwen2-VL │      │  NVIDIA   │
                    │    │  (Local) │      │   (API)   │
                    │    └────┬─────┘      └─────┬─────┘
                    │         │                   │
                    │         └─────────┬─────────┘
                    │                   │
                    └──────────┬────────┘
                               │
                    ┌──────────▼──────────┐
                    │  Structured JSON     │
                    │  (Same format)       │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │  visual_tags/*.json │
                    └─────────────────────┘
```

## Vision Model Comparison

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Qwen2-VL (Local GPU)                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────┐     ┌───────────────┐     ┌──────────────┐          │
│  │  Frame   │────▶│  GPU (CUDA)   │────▶│  JSON Output │          │
│  │  Image   │     │  2B Model     │     │  Description │          │
│  └──────────┘     └───────────────┘     └──────────────┘          │
│                                                                     │
│  • Hardware: RTX 3060+ (6GB VRAM)                                  │
│  • Speed: 1-2 sec/frame                                            │
│  • Cost: Free (one-time download)                                  │
│  • Privacy: 100% local processing                                  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                     NVIDIA API (Cloud Inference)                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────┐     ┌───────────────┐     ┌──────────────┐          │
│  │  Frame   │────▶│  NVIDIA Cloud │────▶│  JSON Output │          │
│  │  Base64  │     │  90B Model    │     │  Description │          │
│  └──────────┘     └───────────────┘     └──────────────┘          │
│      ▲                    │                     ▲                  │
│      │                    │                     │                  │
│      └────── HTTPS ───────┴──── HTTPS ─────────┘                  │
│                                                                     │
│  • Hardware: Any (CPU-only OK)                                     │
│  • Speed: 2-3 sec/frame                                            │
│  • Cost: API credits required                                      │
│  • Privacy: Cloud processing                                       │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## Prompt Flow (Identical for Both Models)

```
┌─────────────────────────────────────────────────────────────┐
│                    Video Metadata                            │
│  • Duration: 45.2s                                          │
│  • Resolution: 1920x1080                                    │
│  • FPS: 30                                                  │
│  • Total keyframes: 15                                      │
│  • Scene changes: 2                                         │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                    Frame Context                             │
│  • Frame number: 5/15                                       │
│  • Timestamp: 12.3s                                         │
│  • Type: scene_change                                       │
│  • Quality: clear                                           │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                 Analysis Prompt Template                     │
│                                                             │
│  "Analyze this video frame and provide a detailed JSON     │
│   response with the following structure:                   │
│   {                                                         │
│     description: 2-3 sentence narrative,                   │
│     people: {...},                                         │
│     scene: {...},                                          │
│     camera: {...},                                         │
│     mood: ...                                              │
│   }"                                                        │
└──────────────────────┬──────────────────────────────────────┘
                       │
            ┌──────────┴──────────┐
            │                     │
     ┌──────▼───────┐      ┌─────▼──────┐
     │   Qwen2-VL   │      │   NVIDIA   │
     │  Inference   │      │    API     │
     └──────┬───────┘      └─────┬──────┘
            │                     │
            └──────────┬──────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                  Structured JSON Output                      │
│  {                                                          │
│    "description": "Woman in white top holding water...",   │
│    "people": {                                             │
│      "count": 1,                                           │
│      "visible": true,                                      │
│      "actions": ["holding bottle", "smiling"]             │
│    },                                                       │
│    "scene": {...},                                         │
│    "camera": {...},                                        │
│    "mood": "happy"                                         │
│  }                                                          │
└─────────────────────────────────────────────────────────────┘
```

## CLI Usage Flow

```
User Command:
┌─────────────────────────────────────────────────────────────┐
│ python src/main.py --input ./videos --step 3 \             │
│   --vision-model nvidia --nvidia-api-key nvapi-xyz          │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                   main.py (CLI)                             │
│  • Parse arguments                                          │
│  • Validate API key (if nvidia)                            │
│  • Create VisionModelConfig                                 │
│  • Create PipelineConfig                                    │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              Step3VisualTagging.__init__                    │
│  • Initialize KeyframeExtractor                             │
│  • Store model_type from config                            │
│  • Don't load analyzer yet (lazy load)                     │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│          Step3VisualTagging._ensure_analyzer_loaded         │
│  if model_type == "nvidia":                                 │
│    analyzer = NVIDIAAnalyzer(api_key, model_name)          │
│  elif model_type == "qwen2vl":                             │
│    analyzer = Qwen2VLAnalyzer(model_name, device)          │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              analyzer.analyze_frame()                       │
│  • Build context-aware prompt                               │
│  • Call vision model (local or API)                        │
│  • Parse JSON response                                      │
│  • Normalize structure                                      │
│  • Return consistent format                                 │
└─────────────────────────────────────────────────────────────┘
```

## Code Architecture

```
src/
├── config.py
│   └── VisionModelConfig
│       ├── model_type: "qwen2vl" | "nvidia"
│       ├── nvidia_api_key: Optional[str]
│       ├── nvidia_model_name: str
│       ├── qwen_model_name: str
│       └── use_quantization: bool
│
├── vision/
│   ├── qwen2vl_analyzer.py
│   │   └── Qwen2VLAnalyzer
│   │       ├── __init__(model_name, device, use_quantization)
│   │       ├── build_prompt(video_context, frame_context)
│   │       ├── analyze_frame(frame_path, contexts)
│   │       ├── _parse_json_response()
│   │       └── _normalize_structure()
│   │
│   └── nvidia_analyzer.py
│       └── NVIDIAAnalyzer
│           ├── __init__(api_key, model_name)
│           ├── build_prompt(video_context, frame_context)
│           ├── analyze_frame(frame_path, contexts)
│           ├── encode_image()
│           ├── _parse_json_response()
│           └── _normalize_structure()
│
└── pipeline/
    └── step3_visual_tagging.py
        └── Step3VisualTagging
            ├── __init__(config)
            ├── _ensure_analyzer_loaded()  ← Model selection
            ├── process(step1_results, phase)
            ├── _process_video()
            └── _analyze_frames_parallel()
```

## Data Flow Example

```
Input: P:\Videos\project\video1.mp4
  │
  ▼
Phase 3a: Extract Keyframes
  │
  ├─ temp_frames/abc123/frame_0001.jpg
  ├─ temp_frames/abc123/frame_0002.jpg
  └─ ...
  │
  ▼
Phase 3b: Vision Analysis (User Choice)
  │
  ├─ Option A: Qwen2-VL (Local GPU)
  │   └─ Load model → Analyze frames → JSON
  │
  └─ Option B: NVIDIA API
      └─ Encode base64 → API call → JSON
  │
  ▼
Output: visual_tags/abc123_visual.json
  {
    "video_id": "abc123...",
    "frames": [
      {
        "timestamp": 0.5,
        "description": "...",
        "people": {...},
        "scene": {...},
        "camera": {...},
        "mood": "..."
      }
    ]
  }
```

## Model Selection Decision Tree

```
                    Start Step 3
                         │
                         ▼
              Do you have a GPU?
                    ┌────┴────┐
                  Yes        No
                    │          │
         ┌──────────┘          └──────────┐
         ▼                                 ▼
  RTX 3060+ (6GB+)?                Use NVIDIA API
    ┌────┴────┐                    (--vision-model nvidia
  Yes        No                     --nvidia-api-key xyz)
    │          │
    │          └──────────────────────────┐
    ▼                                      ▼
Use Qwen2-VL                        Use NVIDIA API
(--vision-model qwen2vl)            or upgrade GPU
 Default option
```
