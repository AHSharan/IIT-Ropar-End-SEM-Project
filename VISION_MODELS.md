# Vision Model Configuration Guide

## Overview

Step 3 (Visual Tagging) supports **two vision models** for analyzing video frames:

1. **Qwen2-VL** (default) - Local GPU inference
2. **NVIDIA API** - Cloud-based inference using Llama 3.2 90B Vision

Both models use **identical prompts** and produce **identical JSON structure**, ensuring consistent output regardless of which model you choose.

---

## Model Comparison

| Feature | Qwen2-VL (Local) | NVIDIA API (Cloud) |
|---------|------------------|---------------------|
| **Model** | Qwen2-VL-2B-Instruct | Llama 3.2 90B Vision |
| **Parameters** | 2 Billion | 90 Billion |
| **Inference** | Local GPU (RTX 3060+) | Cloud API |
| **Cost** | Free (one-time download) | API credits required |
| **Speed** | 1-2 sec/frame (GPU) | 2-3 sec/frame (API) |
| **VRAM** | 2-4GB (with quantization) | None (cloud) |
| **Quality** | Very Good | Excellent |
| **Privacy** | 100% local | Frames sent to NVIDIA |
| **Internet** | Not required | Required |

---

## Usage

### Option 1: Qwen2-VL (Local GPU) - **DEFAULT**

```powershell
# Use local Qwen2-VL model (default)
python src/main.py --input ./videos --step 3

# Explicit specification
python src/main.py --input ./videos --step 3 --vision-model qwen2vl --device cuda
```

**Requirements:**
- CUDA-capable GPU (RTX 3060 6GB or better)
- ~4.4GB model download (first time only)
- CUDA 11.8+ and PyTorch with GPU support

**Advantages:**
- ✅ Free to use
- ✅ 100% private (no data leaves your machine)
- ✅ Fast inference (1-2 sec/frame on RTX 3060)
- ✅ Works offline

**Limitations:**
- ❌ Requires GPU with 6GB+ VRAM
- ❌ Initial model download (~4.4GB)

---

### Option 2: NVIDIA API (Cloud)

```powershell
# Use NVIDIA cloud API with Llama 3.2 90B Vision
python src/main.py --input ./videos --step 3 --vision-model nvidia --nvidia-api-key YOUR_API_KEY
```

**Requirements:**
- NVIDIA API key (get from: https://build.nvidia.com/)
- Internet connection
- `requests` library (already in requirements.txt)

**Advantages:**
- ✅ No GPU required
- ✅ Larger model (90B vs 2B parameters) = better quality
- ✅ No model download needed
- ✅ Works on any machine (CPU-only supported)

**Limitations:**
- ❌ Requires internet connection
- ❌ API costs (check NVIDIA pricing)
- ❌ Frames uploaded to NVIDIA servers
- ❌ Slightly slower (network latency)

---

## Getting NVIDIA API Key

1. Visit: https://build.nvidia.com/
2. Sign in with your NVIDIA account (or create one)
3. Navigate to "API Keys" section
4. Generate a new API key
5. Copy the key (starts with `nvapi-...`)
6. Use it with `--nvidia-api-key` flag

**Example:**
```powershell
python src/main.py --input ./videos --step 3 --vision-model nvidia --nvidia-api-key nvapi-abc123...
```

---

## Configuration in Code

You can also set the vision model programmatically:

```python
from config import PipelineConfig, VisionModelConfig

# Option 1: Qwen2-VL (local)
vision_config = VisionModelConfig(
    model_type="qwen2vl",
    qwen_model_name="Qwen/Qwen2-VL-2B-Instruct",
    use_quantization=True  # Reduces VRAM from 8GB to 2GB
)

# Option 2: NVIDIA API
vision_config = VisionModelConfig(
    model_type="nvidia",
    nvidia_api_key="nvapi-...",
    nvidia_model_name="meta/llama-3.2-90b-vision-instruct"
)

pipeline_config = PipelineConfig(
    input_folder="./videos",
    vision_config=vision_config
)
```

---

## Prompt Structure

Both models use **identical prompts** for consistency:

```
Video: 45.2s, 1920x1080, 30fps
Total keyframes: 15 (2 scene changes, 5 motion moments)
Frame 5/15 at 12.3s (scene_change)

Analyze this video frame and provide a detailed JSON response with the following structure:
{
  "description": "2 sentence detailed description...",
  "people": {
    "count": 0,
    "visible": false,
    "actions": ["action1"],
    "expressions": ["expression1"]
  },
  "scene": {
    "location_type": "bedroom/office/street",
    "indoor_outdoor": "indoor/outdoor",
    "lighting": "natural/artificial",
    "description": "detailed environment description"
  },
  "camera": {
    "shot_type": "close-up/medium-shot/wide-shot",
    "angle": "eye-level/high-angle/low-angle",
    "movement": "static/panning/handheld"
  },
  "mood": "emotional tone"
}
```

---

## Output Format

Both models produce **identical JSON structure**:

```json
{
  "description": "A woman in a white polka-dotted top is holding a yellow water bottle and smiling at the camera. The scene takes place outdoors with greenery in the background.",
  "people": {
    "count": 1,
    "visible": true,
    "faces_visible": 1,
    "actions": ["holding water bottle", "smiling"],
    "expressions": ["happy and cheerful"]
  },
  "scene": {
    "location_type": "outdoor",
    "indoor_outdoor": "outdoor",
    "lighting": "natural",
    "time_of_day": "day",
    "description": "Outdoor setting with greenery and trees in the background"
  },
  "camera": {
    "shot_type": "close-up",
    "angle": "eye-level",
    "movement": "static"
  },
  "mood": "happy and cheerful",
  "frame_path": "temp_frames/video_id/frame_0001.jpg",
  "model": "qwen2-vl" // or "nvidia-llama-3.2-90b-vision"
}
```

---

## When to Use Which Model?

### Use **Qwen2-VL** (Local) if:
- ✅ You have a CUDA GPU (RTX 3060+ with 6GB VRAM)
- ✅ You want 100% privacy (no data upload)
- ✅ You process videos frequently (one-time setup)
- ✅ You want to work offline
- ✅ You want zero per-frame costs

### Use **NVIDIA API** if:
- ✅ You don't have a compatible GPU
- ✅ You need highest quality analysis (90B model)
- ✅ You process videos occasionally (no GPU investment)
- ✅ You're comfortable with cloud processing
- ✅ You want to test without GPU setup

---

## Performance Benchmarks

**Test Setup:** 36 videos, 25 frames/video average (900 total frames)

| Model | Hardware | Total Time | Per Frame | Total Cost |
|-------|----------|------------|-----------|------------|
| Qwen2-VL | RTX 3060 6GB | ~15-20 min | 1-2 sec | $0 (free) |
| NVIDIA API | Any (cloud) | ~20-30 min | 2-3 sec | ~$X.XX* |

*Check NVIDIA pricing for current API costs

---

## Troubleshooting

### Qwen2-VL Issues

**"CUDA out of memory":**
- Enable quantization (default): `use_quantization=True`
- Reduce batch size: `max_workers=1` in config
- Use smaller Qwen model (if available)

**"No CUDA GPU available":**
- Use `--device cpu` (very slow, not recommended)
- Or switch to NVIDIA API: `--vision-model nvidia`

### NVIDIA API Issues

**"API key required":**
- Provide key via `--nvidia-api-key` flag
- Or set in config: `nvidia_api_key="nvapi-..."`

**"Rate limit exceeded":**
- NVIDIA API has rate limits (check your plan)
- Add delays between requests (built-in backoff)
- Upgrade to higher tier plan

**"Network timeout":**
- Check internet connection
- Increase timeout in code (default: 30s)
- Retry failed frames

---

## Summary

Both vision models are production-ready and produce identical output. Choose based on your hardware, budget, and privacy requirements.

**Recommended:** Start with **Qwen2-VL** if you have a GPU. Switch to **NVIDIA API** for CPU-only machines or when you need the highest quality analysis.
