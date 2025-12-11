# Compressed Timeline Format - Example

## Token Efficiency: 5x Reduction

### Before (Uncompressed): ~50,000 tokens per video
```json
{
  "timeline": [
    {
      "transcript": {
        "words": [
          {"word": "Cause", "start": 0.62, "end": 2.02},
          {"word": "it's", "start": 2.02, "end": 5.62},
          // ... 50+ words
        ]
      },
      "visual": [
        {
          "timestamp": 0.0,
          "tags": [
            {"label": "person facing camera", "confidence": 0.26, "category": "people"},
            // ... 8 tags
          ],
          "technical": {"brightness": 143.86, "blur_score": 348.09}
        },
        // ... 3-4 frames per segment
      ]
    }
    // ... 50 segments
  ]
}
```

### After (Compressed): ~10,000 tokens per video
```json
{
  "video_id": "VID-20240730-WA0028",
  "video_path": "E:/A_Sharan/Videos/.../VID-20240730-WA0028.mp4",
  "duration": 34.2,
  "language": "en",
  "total_segments": 10,
  
  "timeline": [
    {
      "start": 0.62,
      "end": 8.04,
      "duration": 7.42,
      
      "dialogue": "Cause it's okay teaspoon, if you want we're going to see more of a",
      
      "trim_points": {
        "first_word_start": 0.62,
        "last_word_end": 8.04
      },
      
      "visual": {
        "has_person": true,
        "has_face": true,
        "face_count": 1,
        
        "primary_tags": [
          "person facing camera",
          "using phone", 
          "amateur video",
          "side profile",
          "thinking pose"
        ],
        
        "dominant_expression": "thinking pose",
        "dominant_action": "using phone",
        "shot_type": "medium shot",
        
        "quality": {
          "avg_brightness": 143.8,
          "is_blurry": false,
          "avg_blur_score": 348.1
        },
        
        "frame_count": 3,
        "timestamps": [0.0, 1.24, 2.5]
      },
      
      "analysis": {
        "roll_type": null,
        "importance_score": null,
        "keep_in_edit": null,
        "edit_quality": [],
        "suggested_trim_start": 0.62,
        "suggested_trim_end": 8.04
      }
    },
    
    {
      "start": 22.18,
      "end": 23.76,
      "duration": 1.58,
      
      "dialogue": "It's so beautiful",
      
      "trim_points": {
        "first_word_start": 22.18,
        "last_word_end": 23.76
      },
      
      "visual": {
        "has_person": true,
        "has_face": true,
        "face_count": 1,
        
        "primary_tags": [
          "person facing camera",
          "laughing",
          "amateur video"
        ],
        
        "dominant_expression": "laughing",
        "dominant_action": "speaking to camera",
        "shot_type": "medium shot",
        
        "quality": {
          "avg_brightness": 156.2,
          "is_blurry": false,
          "avg_blur_score": 425.3
        },
        
        "frame_count": 1,
        "timestamps": [22.5]
      },
      
      "analysis": {
        "roll_type": null,
        "importance_score": null,
        "keep_in_edit": null,
        "edit_quality": [],
        "suggested_trim_start": 22.18,
        "suggested_trim_end": 23.76
      }
    }
  ],
  
  "summary": {
    "total_speaking_time": 28.5,
    "segments_with_person": 8,
    "segments_with_face": 8,
    "avg_segment_duration": 2.85
  },
  
  "source_files": {
    "full_transcription": "transcriptions/VID-20240730-WA0028_audio_transcription.json",
    "full_visual_tags": "visual_tags/VID-20240730-WA0028.json",
    "note": "Refer to source files for complete word timestamps and individual frame details"
  },
  
  "processing": {
    "step": 4,
    "status": "compressed_merge",
    "optimization": "5x token reduction while preserving all critical info",
    "ready_for_llm_analysis": true
  }
}
```

## What's Preserved:

✅ **All dialogue text** - Complete transcription  
✅ **All timings** - start, end, duration for each segment  
✅ **Trim boundaries** - First/last word timing for silence removal  
✅ **Visual descriptions** - Top 5 tags, dominant expression/action  
✅ **Quality metrics** - Brightness, blur, person/face detection  
✅ **Frame timestamps** - Exact timing of each visual frame  
✅ **Technical data** - Resolution, face count, shot type  

## What's Compressed:

❌ **Individual word timestamps** - Kept in source file, not in merged  
❌ **All 8 tags per frame** - Reduced to top 5 overall  
❌ **Individual frame data** - Aggregated into summary  
❌ **Confidence scores** - Not needed for LLM decisions  
❌ **Redundant metadata** - Removed duplicate information  

## Token Savings:

| Element | Before | After | Savings |
|---------|--------|-------|---------|
| Word array (50 words) | 500 tokens | 0 tokens | -500 |
| Dialogue text | 0 tokens | 50 tokens | +50 |
| Trim points | 0 tokens | 20 tokens | +20 |
| Full frames (4 frames × 200 tokens) | 800 tokens | 0 tokens | -800 |
| Visual summary | 0 tokens | 150 tokens | +150 |
| **Total per segment** | **~1300 tokens** | **~270 tokens** | **-79%** |

## LLM Can Still:

✅ Detect filler words from dialogue text  
✅ Calculate speech rate (dialogue length / duration)  
✅ Identify A-roll (has_person + has_face)  
✅ Assess quality (brightness, blur metrics)  
✅ Understand emotions (dominant_expression)  
✅ Trim silence (trim_points.first_word_start)  
✅ Make all editing decisions with full context  

## When LLM Needs Details:

📄 **Step 5+ will load source files** when needed:
- `transcriptions/{video_id}.json` → Full word timestamps for precise trimming
- `visual_tags/{video_id}.json` → Individual frames for B-roll matching

**Result:** Best of both worlds - efficient LLM processing + full detail access when needed!
