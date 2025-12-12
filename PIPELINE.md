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
- **Step 3**: Visual tagging (**Qwen2-VL-2B-Instruct** - rich semantic understanding)
- **Step 4**: Compressed merger (36 files, 7KB avg, 79% token reduction)

### 🔄 In Progress:
- **Step 3 Enhancement**: Testing structure normalization & investigating "analysis failed" frames (~10-15%)

### ⏳ Pending:
- **Step 3 Restructure**: Split into 3a (frame extraction) + 3b (VLM analysis) for better progress tracking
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
- VLM Analysis: 2-5 seconds/frame on RTX 3060 6GB
- Processing Time: 30-60 minutes for 36 videos (~600-900 frames total)
- Structure Normalization: Type validation layer ensures consistent JSON output

Quality vs CLIP:
- CLIP output: Generic tags ["person", "outdoor", "smiling", "trees"]
- VLM output: Rich semantics
  * Specific objects: "yellow water bottle", "white polka-dotted top", "gold necklace"
  * Detailed activities: "holding and looking at water bottle", "woman embracing a man"
  * Emotions: "happy and cheerful", "neutral", "positive"
  * Camera awareness: "close-up", "eye-level", "static", "handheld-shake"
  * Scene context: "outdoor", "natural lighting", "greenery in background"
- Trade-off: 10-20x slower processing for dramatically richer data (worth it for LLM decisions)

Proposed Step 3 Restructure (3a + 3b):
- Step 3a: Frame Extraction
  * Extract all keyframes to folders: temp_frames/{video_id}/frame_XXXX.jpg
  * Progress tracking: "Extracting Video X/36, Frame Y/Z"
  * Save frame metadata (timestamps, technical analysis)
  * Output: Frame directories ready for VLM
- Step 3b: VLM Analysis
  * Load extracted frames, run Qwen2-VL analysis
  * Progress bars: "Analyzing Video X/36: Frame Y/Z"
  * Combine VLM results with frame metadata
  * Output: visual_tags JSON files
- Benefits: Better visibility, debugging, resumability (can re-run 3b without re-extraction)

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
