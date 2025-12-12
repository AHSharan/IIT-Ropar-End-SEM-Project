# Pipeline Architecture

## Overview
Multi-stage video processing pipeline that transforms raw video clips into DaVinci Resolve XML timelines.

```
Input: Video Files (.mp4, .mov, .avi)
    ↓
[Step 1: Ingestion] → Extract audio + metadata
    ↓
[Step 2: Transcription] → Whisper (multi-language) → Word-level timestamps
    ↓
[Step 3: Visual Analysis] → Qwen2-VL → Rich scene understanding
    ↓
[Step 4: Audio-Visual Merge] → Compressed timeline (5x token reduction)
    ↓
[Step 5: LLM A-roll Assembly] → Claude/GPT → Editing decisions
    ↓
[Step 6: B-roll Matching] → Keyword search + visual similarity
    ↓
[Step 7: Music Integration] → Mood detection + audio ducking
    ↓
[Step 8: Audio Cleanup] → Silence trimming + normalization
    ↓
[Step 9: Color Grading] → Brightness/contrast corrections
    ↓
[Step 10: XML Export] → DaVinci Resolve FCPXML timeline
    ↓
Output: project_timeline.fcpxml (ready to import)
```

## Current Status

### ✅ Completed Steps:
- **Step 1**: Audio extraction (36 videos, FFmpeg)
- **Step 2**: Transcription (35/36 videos, Whisper base, multi-language: en/hi/te)
- **Step 3**: Visual tagging (**Qwen2-VL-2B-Instruct** with context-aware prompts)
  * Phase 3a: Keyframe extraction (optimized with 480p resize, JPEG 85)
  * Phase 3b: Parallel VLM analysis (2-3 workers, ~2-3x speedup)
  * Context injection: Video/frame metadata in prompts
  * Rich descriptions: 2-3 sentence narratives + structured JSON
- **Step 4**: Compressed merger (36 files, 7KB avg, 79% token reduction)

### 🔄 In Progress:
- **Step 3 Testing**: Validating context-aware prompts and parallel processing on full dataset

### ⏳ Pending:
- **Step 5**: LLM A-roll assembly
- **Steps 6-10**: B-roll, music, audio, color, XML export

## Data Flow

### Step 1 → Step 2:
```
Input: video_path
Output: {file_id, video_path, audio_path, metadata}
```

### Step 2 → Step 3:
```
Input: audio_path
Output: {segments: [{text, start, end, words}], language}
```

### Step 3 → Step 4:
```
Input: video_path
Output: {frames: [{timestamp, objects, scene, people, activity, camera, mood}]}

Step 3 Details (Qwen2-VL Integration):
- Model: Qwen2-VL-2B-Instruct (4.4GB, GPU-accelerated)
- Keyframe Extraction: Adaptive HSV+Bhattacharyya scene detection
  * Motion checking: 4 FPS (6x faster than per-frame)
  * Scene threshold: 0.5 (normalized Bhattacharyya distance)
  * Debounce duration: 0.5s (persistence filter for false positives)
  * Static interval: 2s (mandatory frame every 2 seconds)
  * Frame limits: 15-25 frames/video (adaptive based on duration)
- VLM Analysis: 2-5 seconds/frame on RTX 3060 6GB (sequential), ~1-2 sec/frame (parallel)
- Processing Time: Phase 3a ~1-2 min, Phase 3b ~10-20 min (parallel processing, 36 videos)
- Structure Normalization: Type validation layer ensures consistent JSON output

**Step 3 Architecture (3a + 3b Split):**
- **Phase 3a**: Frame Extraction Only
  * Extracts keyframes to temp_frames/{video_id}/frame_XXXX.jpg
  * Saves keyframes_metadata.json (timestamps, technical analysis, frame types)
  * Optimizations: 480p resize for scene detection, JPEG quality 85
  * Progress: tqdm bar shows "Step 3 (3a): video.mp4"
  * Runtime: ~1-2 minutes for 36 videos
  * VLM model NOT loaded (saves 4.4GB memory)
- **Phase 3b**: VLM Analysis Only
  * Loads pre-extracted frames from Phase 3a
  * Lazy VLM initialization (only loads when needed)
  * Context-aware prompts with video/frame metadata:
    - Video-level: duration, resolution, fps, total keyframes, scene changes
    - Frame-level: frame number, timestamp, type (scene_change/motion/interval), blur status
  * Parallel processing: 2-3 workers with ThreadPoolExecutor (~2-3x speedup)
  * Progress: tqdm bars at video-level and frame-level
  * Output: visual_tags JSON with rich descriptions + structured data
  * Runtime: ~10-20 minutes (vs 30-60 min sequential)
- **Benefits**: Better progress visibility, resumability, lazy loading, parallel speedup

**VLM Prompt Structure:**
```
Video: 45.2s, 1920x1080, 30fps
Total keyframes: 15 (2 scene changes, 5 motion moments)
Frame 5/15 at 12.3s (scene_change)

Analyze this video frame and provide a detailed JSON response...
{
  "description": "2-3 sentence narrative...",
  "objects": [...],
  "people": {...},
  ...
}
```

Quality vs CLIP:
- CLIP output: Generic tags ["person", "outdoor", "smiling", "trees"]
- VLM output: Rich semantics
  * Specific objects: "yellow water bottle", "white polka-dotted top", "gold necklace"
  * Detailed activities: "holding and looking at water bottle", "woman embracing a man"
  * Emotions: "happy and cheerful", "neutral", "positive"
  * Camera awareness: "close-up", "eye-level", "static", "handheld-shake"
  * Scene context: "outdoor", "natural lighting", "greenery in background"
  * Narrative descriptions: Full sentences describing what's happening
- Trade-off: 10-20x slower processing for dramatically richer data (worth it for LLM decisions)

Known Issues:
- ~10-15% of frames get "analysis failed" (VLM returns default response) - investigating
- Occasional markdown wrapping (parser strips code blocks automatically)
- Type inconsistencies (normalization layer fixes: objects→strings, text_visible→list, etc.)
```

### Step 4 → Step 5:
```
Input: transcription + visual_tags
Output: {timeline: [{dialogue, trim_points, visual, analysis}]}
Format: Compressed (10k tokens/video)
```

## Key Design Decisions

1. **Token Optimization**: Step 4 compresses data 5x (50k→10k tokens/video) to fit more videos in LLM context
2. **Multi-language Support**: Language pool [en, hi, te] with auto-detection
3. **VLM-first Architecture**: Qwen2-VL-2B-Instruct provides rich semantic understanding in single model
   - Replaces multi-model approach (CLIP + YOLO + MediaPipe)
   - Single model: objects, people, scene, camera, mood, activities, emotions
   - GPU-accelerated: RTX 3060 6GB (CUDA 11.8)
   - Structure normalization ensures consistent output for LLM consumption
4. **Optimized Keyframe Extraction**: HSV+Bhattacharyya scene detection with adaptive intervals
   - 4 FPS motion checking (6x faster than per-frame analysis)
   - 0.5s debounce duration filters false scene changes
   - 2s static interval ensures comprehensive coverage
   - Adaptive frame limits: 15-25 frames/video based on duration
5. **Modular Steps**: Each step can run standalone, loads previous results from JSON
6. **Source Preservation**: Compressed timeline references full source files for detail access

## Output Structure

### Final Timeline (Step 4 output):
```json
{
  "video_id": "...",
  "timeline": [
    {
      "start": 0.62,
      "end": 8.04,
      "dialogue": "...",
      "trim_points": {"first_word_start": 0.62, "last_word_end": 8.04},
      "visual": {
        "objects": ["yellow water bottle", "white polka-dotted top", "gold necklace"],
        "scene": {"location_type": "outdoor", "lighting": "natural", "background": "greenery"},
        "people": {
          "count": 1,
          "visible": true,
          "pose": "standing",
          "actions": ["holding water bottle"],
          "expressions": ["happy and cheerful"],
          "looking_at": "camera"
        },
        "activity": "holding and looking at a water bottle",
        "camera": {"shot_type": "close-up", "angle": "eye-level", "movement": "static"},
        "mood": "happy and cheerful"
      },
      "analysis": {
        "roll_type": null,  // Step 5 fills this
        "importance_score": null,
        "keep_in_edit": null
      }
    }
  ]
}
```

---

**Last Updated**: December 12, 2025 - Step 3 context-aware VLM processing complete
- **Step 3 Phase Split**: 3a (frame extraction) + 3b (VLM analysis) implemented with `--phase` parameter
- **Lazy VLM Loading**: Model only loads for Phase 3b/all (saves 4.4GB for 3a)
- **Parallel VLM Processing**: ThreadPoolExecutor with 2-3 workers (~2-3x speedup, 30-60 min → 10-20 min)
- **Context-Aware Prompts**: VLM receives video metadata (duration, resolution, fps) + frame context (number, timestamp, type, blur)
- **Rich Descriptions**: Added 2-3 sentence narrative descriptions to VLM output alongside structured JSON
- **Progress Tracking**: tqdm progress bars at video-level and frame-level
- **Phase 3a Optimizations**: 480p resize for scene detection (~10-20% faster), JPEG quality 85
- **Processing time**: Phase 3a ~1-2 min (frame extraction), Phase 3b ~10-20 min (VLM parallel)
- Next: Test full pipeline, then Step 5 (LLM A-roll assembly)

**Branch**: step3vlm
