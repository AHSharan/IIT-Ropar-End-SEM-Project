# Step 3: Visual Tagging - Implementation Complete

## Overview

Step 3 extracts keyframes from videos and analyzes them using **CLIP + OpenCV hybrid approach** for comprehensive visual understanding.

## Architecture

### Components Created

1. **`src/utils/keyframe_extractor.py`** - Smart frame extraction
   - Interval-based extraction (every 2.5s by default)
   - Scene change detection using histogram difference
   - Automatic deduplication (removes frames < 1s apart)
   - OpenCV technical analysis (face detection, blur detection, brightness)

2. **`src/vision/clip_analyzer.py`** - CLIP semantic analysis
   - Zero-shot classification with 100+ semantic categories
   - 512-dimensional embeddings for similarity search
   - Scene description generation
   - Shot type detection
   - Person/speaker visibility detection

3. **`src/pipeline/step3_visual_tagging.py`** - Orchestration
   - Processes all videos sequentially
   - Extracts frames to `temp_frames/{video_id}/` (temporary)
   - Analyzes with CLIP in batches of 8
   - Saves visual tags JSON to `visual_tags/`
   - Auto-cleans up temp frames after each video

4. **`src/config.py`** - Enhanced configuration
   - Added `KeyframeConfig` with 100+ semantic categories
   - Configurable extraction parameters
   - Comprehensive taxonomy for LLM context

## Visual Categories (100+ Labels)

The CLIP analyzer uses **12 category groups** with extensive labels:

### 1. People (8 labels)
- `person visible`, `multiple people`, `no people visible`
- `person facing camera`, `person looking away`, `side profile`
- `group of people`, `crowd`

### 2. Actions (13 labels)
- `speaking to camera`, `talking`, `gesturing with hands`
- `pointing at something`, `writing`, `reading`
- `typing on keyboard`, `using phone`, `holding object`
- `walking`, `sitting`, `standing`, `lying down`
- `working on computer`, `presenting`, `demonstrating`

### 3. Expressions (6 labels)
- `smiling`, `laughing`, `serious expression`
- `surprised face`, `thinking pose`, `concentrated look`

### 4-5. Indoor/Outdoor Spaces (17 labels)
- Indoor: `bedroom`, `living room`, `kitchen`, `office`, `workspace`, etc.
- Outdoor: `outdoor scene`, `street`, `park`, `garden`, `balcony`, etc.

### 6. Shot Types (7 labels)
- `close-up shot`, `extreme close-up`, `medium shot`
- `wide shot`, `over the shoulder`, `point of view shot`

### 7-9. Objects (30+ labels)
- Electronics: `laptop computer`, `phone in hand`, `keyboard`, `monitor`
- Furniture: `desk`, `table`, `chair`, `bed visible`, `sofa`
- Items: `books visible`, `papers or documents`, `bag`, `cup`, `food`

### 10-11. Lighting & Quality (16 labels)
- Lighting: `well lit`, `dim lighting`, `natural light`, `backlit`
- Quality: `sharp focus`, `blurry image`, `shaky camera`, `stable shot`

### 12. Screen Content, Camera, Details (15+ labels)
- `text on screen`, `code visible`, `website visible`
- `static camera`, `camera moving`, `panning shot`
- `cluttered space`, `organized space`, `busy background`

## Output Format

### Visual Tags JSON Structure

```json
{
  "video_id": "VID_20240730_162143",
  "video_path": "E:\\path\\to\\video.mp4",
  "duration": 37.5,
  "total_keyframes": 16,
  "analysis_model": "CLIP ViT-B/32 + OpenCV",
  "timeline": [
    {
      "timestamp": 0.0,
      "frame_type": "interval",
      
      // CLIP Semantic Analysis
      "tags": [
        {"label": "person visible", "confidence": 0.92, "category": "people"},
        {"label": "indoor scene", "confidence": 0.87, "category": "indoor_spaces"},
        {"label": "speaking to camera", "confidence": 0.76, "category": "actions"}
      ],
      "scene_description": "person visible, indoor scene, and speaking to camera",
      "embedding": [0.123, -0.456, 0.789, ...],  // 512-dim vector
      
      // Derived Semantic Info
      "shot_type": "medium shot",
      "has_person": true,
      "speaker_visible": true,
      
      // OpenCV Technical Analysis
      "technical": {
        "has_face": true,
        "face_count": 1,
        "brightness": 128.5,
        "is_blurry": false,
        "blur_score": 245.3,
        "edge_density": 0.15,
        "resolution": "1920x1080"
      },
      
      // LLM Placeholders (Step 6)
      "roll_type": "",
      "importance_score": null,
      "keep_in_edit": null
    }
    // ... more timestamps
  ]
}
```

## Usage

### Run Step 3 Standalone

```bash
# After Step 1 & 2 are complete
python run.py --input "E:\Videos\Video clipsss" --step 3 --device cpu
```

### Run Full Pipeline (Steps 1-3)

```bash
python run.py --input "E:\Videos\Video clipsss" --device cpu
```

## Configuration

All settings in `src/config.py` → `KeyframeConfig`:

```python
keyframe_config = KeyframeConfig(
    # Extraction
    interval_fps=0.4,          # Every 2.5 seconds
    scene_threshold=30.0,      # Scene change sensitivity
    min_frame_gap=1.0,         # Min 1 second between frames
    max_frames_per_video=25,   # Cap frames per video
    
    # Storage
    jpeg_quality=85,           # JPEG compression
    cleanup_temp=True,         # Auto-delete temp frames
    
    # CLIP
    confidence_threshold=0.23  # Min confidence for tags
)
```

## Processing Flow

1. **Extract Keyframes** (2-3 seconds per video)
   - Read video with OpenCV
   - Detect scene changes via histogram diff
   - Add interval-based frames
   - Merge and deduplicate
   - Save to `temp_frames/{video_id}/`

2. **Analyze with CLIP** (2-3 seconds per frame)
   - Load frame as PIL Image
   - Encode image → 512-dim vector
   - Compare to 100+ text prompts
   - Filter by confidence threshold
   - Generate scene descriptions

3. **Technical Analysis** (< 0.1 second per frame)
   - Face detection (Haar Cascade)
   - Blur detection (Laplacian variance)
   - Brightness analysis (mean pixel value)
   - Edge density (Canny edges)

4. **Save & Cleanup**
   - Combine CLIP + OpenCV results
   - Save to `visual_tags/{video_id}.json`
   - Delete temp frames automatically

## Performance Estimates

### 36 Videos × 15 Frames Each = 540 Frames

- **Frame Extraction**: ~0.5 sec/frame = 4.5 minutes
- **CLIP Analysis**: ~2.5 sec/frame = 22.5 minutes
- **Technical Analysis**: ~0.1 sec/frame = 1 minute
- **Total**: ~28 minutes (acceptable overnight run)

### Disk Usage

- **Temp frames**: 2-3 MB during processing (auto-deleted)
- **Visual tags JSON**: 5-10 KB per video = 360 KB total
- **Embeddings**: 512 × 4 bytes × 15 frames = ~30 KB per video

## Next Steps

### Step 4: Audio-Visual Merger

Combine `transcriptions/` + `visual_tags/` → `final_metadata/`:

```json
{
  "video_id": "VID_20240730_162143",
  "duration": 37.5,
  "timeline_merged": [
    {
      "timestamp": 0.0,
      "audio": {
        "text": "Hey guys, so finally, I am in my room",
        "words": [...],
        "language": "en"
      },
      "visual": {
        "tags": [...],
        "scene_description": "...",
        "has_person": true
      }
    }
  ]
}
```

### Step 6: LLM Classification

Fill in placeholders:
- `roll_type`: "a-roll" (talking head) or "b-roll" (visuals)
- `importance_score`: 0.0-1.0 (keep in final edit?)
- `keep_in_edit`: True/False

## Installation

Install new dependencies:

```bash
pip install opencv-python pillow numpy
pip install git+https://github.com/openai/CLIP.git
```

Or use requirements.txt:

```bash
pip install -r requirements.txt
```

## Troubleshooting

### Issue: CLIP import error
**Solution**: Install CLIP from GitHub
```bash
pip install git+https://github.com/openai/CLIP.git
```

### Issue: OpenCV import error
**Solution**: Install opencv-python
```bash
pip install opencv-python
```

### Issue: Slow processing on CPU
**Solution**: Expected behavior. CLIP takes 2-3 sec/frame on CPU. For faster processing:
- Use `--device cuda` if NVIDIA GPU available
- Reduce `max_frames_per_video` to extract fewer frames
- Increase `confidence_threshold` to get fewer tags

### Issue: Out of memory
**Solution**: 
- Close other applications
- Reduce batch size in `clip_analyzer.py` (default: 8)
- Process fewer videos at once

## Summary

✅ **Implemented**: Smart hybrid keyframe extraction (interval + scene change)
✅ **Implemented**: CLIP zero-shot classification with 100+ categories
✅ **Implemented**: OpenCV technical analysis (faces, blur, brightness)
✅ **Implemented**: Timeline-based JSON output with embeddings
✅ **Implemented**: Automatic temp frame cleanup
✅ **Implemented**: CLI integration (`--step 3`)

🔜 **Next**: Step 4 (Audio-Visual Merger)
🔜 **Next**: Step 6 (LLM Classification)
