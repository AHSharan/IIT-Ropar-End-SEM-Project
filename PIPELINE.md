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
[Step 4: Audio-Visual Merge] → Visual-primary timeline + full metadata
    ↓
[Step 4b: Timeline Compression] → Fuzzy segmentation (80% size reduction)
    ↓
[Step 4c: LLM Video Summary] → Short narrative + A-roll/B-roll classification
    ↓
[Step 5: LLM Editing Decisions] → Frame-level keep/cut decisions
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
- **Step 4**: Audio-Visual Merger (31/36 videos, visual-primary timeline)
  * Timeline driven by keyframes (not audio segments)
  * Zero data loss: Full metadata + word-level transcription preserved
  * Output: 3.9-105 KB per video (~35 KB avg), final_metadata/*.merged.json
  * Edge cases: Sparse audio, silent videos, blurry frames handled
- **Step 4b**: Timeline Compression (30/31 videos, fuzzy segmentation)
  * Frame aggregation: 25 keyframes → 6-8 segments (70% reduction)
  * Removed: Individual words, per-frame edge_density, lighting, resolution
  * Global metadata: Resolution + avg edge density at top level
  * Speech timeline: Separate full-sentence timeline (no word-level)
  * Compression: 53 KB → 6-10 KB (80-85% reduction)
  * Output: 1.6-21 KB per video (~7 KB avg), compressed_metadata/*.compressed.json

### 🔄 In Progress:
- None

### ⏳ Pending:
- **Step 4c**: LLM Video Summary (TODO)
  * Input: Step 4b compressed timeline (~7 KB per video)
  * Process: LLM generates concise video summary with:
    - Short narrative description of entire video (2-3 sentences)
    - Primary technical details (resolution, duration, language, speech coverage %)
    - A-roll/B-roll classification for each segment
    - In-depth recognition: Person continuity, location consistency, activity flow
    - Compressed timeline: Start/end times with dialogue + activity description
  * Output: Ultra-compressed summary (~2-3 KB) for fast LLM context loading
  * Goal: Enable Step 5 to process 10-15 videos in single LLM call (vs 1-2 with Step 4b)
  * **API Rate Limiting Strategy (Round Robin)**:
    - Free tier limitation: ~15 RPM per Google account
    - Solution: Rotate between 3 Google accounts (Account A/B/C with Key 1/2/3)
    - Effective throughput: 45 RPM total (3x speedup)
    - Key Manager: Round-robin rotation with automatic failover on rate limit
    - Architecture: Account A (Key 1) → Account B (Key 2) → Account C (Key 3) → repeat
- **Step 5**: LLM Frame-Level Editing Decisions
  * Input: Step 4c summaries (batch of videos)
  * Process: LLM decides keep/cut for each segment across multiple videos
  * Output: Editing decisions with importance scores and rationale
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

Step 3 Details (Vision Model Integration):
- **Vision Models**: Two options with identical output
  * **Qwen2-VL-2B-Instruct** (default): Local GPU inference, 4.4GB model, free
  * **NVIDIA Llama 3.2 90B Vision**: Cloud API inference, higher quality, requires API key
- **Model Selection**: `--vision-model qwen2vl` (default) or `--vision-model nvidia`
- **Prompt**: Identical context-aware prompts for both models ensure consistent JSON structure
- Keyframe Extraction: Adaptive HSV+Bhattacharyya scene detection
  * Motion checking: 4 FPS (6x faster than per-frame)
  * Scene threshold: 0.5 (normalized Bhattacharyya distance)
  * Debounce duration: 0.5s (persistence filter for false positives)
  * Static interval: 2s (mandatory frame every 2 seconds)
  * Frame limits: 15-25 frames/video (adaptive based on duration)
- VLM Analysis: 
  * Qwen2-VL: 1-2 sec/frame on RTX 3060 6GB (parallel processing)
  * NVIDIA API: 2-3 sec/frame (cloud inference)
- Processing Time: Phase 3a ~1-2 min, Phase 3b ~10-30 min (36 videos)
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

### Step 4 → Step 4b → Step 4c → Step 5:
```
Step 4 Output (Visual-Primary Timeline):
- File: final_metadata/{video_id}_merged.json (~35 KB avg)
- Structure: {metadata, timeline: [{timestamp, dialogue, visual, speech_timing}], full_transcription}
- Zero data loss: Complete word-level transcription + all Qwen2-VL analysis preserved

Step 4b Output (Compressed Segments):
- File: compressed_metadata/{video_id}_compressed.json (~7 KB avg, 80% reduction)
- Structure: {metadata, speech_timeline, visual_segments: [{start, end, description, dialogue, people, scene, camera}]}
- Removed: Individual words, per-frame resolution/edge_density, lighting field
- Aggregation: Consecutive similar frames merged using fuzzy logic (shot type, person visibility, speech boundaries)

Step 4c Output (LLM Video Summary) - TODO:
- File: video_summaries/{video_id}_summary.json (~2-3 KB target)
- Structure: {
    video_narrative: "Short 2-3 sentence description",
    technical: {duration, resolution, language, speech_coverage_percent},
    segments: [{start, end, roll_type: "a-roll"|"b-roll", activity, has_speech}],
    recognition: {person_continuity, location_consistency, primary_activity}
  }
- Goal: Ultra-compact format for batch LLM processing in Step 5

Step 5 Input (Batch Processing):
- Input: 10-15 video summaries from Step 4c in single LLM context
- Output: Editing decisions with keep/cut, importance scores, transitions
```

## Key Design Decisions

1. **Token Optimization Strategy**:
   - Step 4: Zero data loss (35 KB avg) - source of truth with full metadata
   - Step 4b: Fuzzy segmentation (7 KB avg, 80% reduction) - compressed timeline for analysis
   - Step 4c (TODO): LLM summarization (2-3 KB target, 95% reduction) - ultra-compact for batch processing
   - Goal: Process 10-15 videos in single Step 5 LLM call vs 1-2 videos with Step 4b alone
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

**Last Updated**: December 13, 2025 - Step 4b compression complete, Step 4c planned
- **Step 4**: Visual-primary timeline merger implemented
  * 31/36 videos merged successfully (5 missing visual tags from Step 3b)
  * Timeline driven by keyframes with speech overlay (not audio-driven)
  * Zero data loss: Full transcription + complete Qwen2-VL analysis preserved
  * Output: 3.9-105 KB per video (~35 KB avg)
- **Step 4b**: Fuzzy segmentation compression implemented
  * 30/31 videos compressed successfully (1 file error to fix)
  * Frame aggregation: Consecutive similar frames merged using heuristics
  * Break points: Shot change, person visibility, speech boundary, mood shift, quality change
  * Removed: Individual words (kept full sentences), per-frame resolution/edge_density, lighting
  * Global metadata: Resolution + avg edge_density at top level
  * Compression: 53 KB → 6-10 KB per video (80-85% reduction, avg 7 KB)
  * Output: 1.6-21 KB range across 30 videos
- **Step 4c (TODO)**: LLM video summarization planned
  * Goal: Ultra-compact summary (~2-3 KB) for batch LLM processing
  * Features: Video narrative, A-roll/B-roll classification, activity recognition
  * Target: Enable 10-15 videos per Step 5 LLM call
- Next: Fix Step 4b error (1 file), implement Step 4c, then Step 5 (batch editing decisions)

**Branch**: step3vlm
