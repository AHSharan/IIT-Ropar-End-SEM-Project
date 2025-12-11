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
- **Step 3**: Visual tagging (CLIP + OpenCV → **Upgrading to Qwen2-VL**)
- **Step 4**: Compressed merger (36 files, 7KB avg, 79% token reduction)

### 🔄 In Progress:
- **Step 3 (v2)**: Replacing CLIP with Qwen2-VL-2B for rich scene understanding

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
Output: {frames: [{timestamp, objects, scene, people, activity}]}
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
3. **VLM over Multi-model**: Qwen2-VL replaces CLIP+YOLO+MediaPipe for deeper understanding
4. **Modular Steps**: Each step can run standalone, loads previous results from JSON
5. **Source Preservation**: Compressed timeline references full source files for detail access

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
        "objects": ["person", "phone", "bed"],
        "scene": {"type": "bedroom", "lighting": "artificial"},
        "person": {"pose": "sitting", "expression": "smiling"},
        "activity": "recording selfie video"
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

**Last Updated**: Step 3 VLM integration (Branch: step3vlm)
