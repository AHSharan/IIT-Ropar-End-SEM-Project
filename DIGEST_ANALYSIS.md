# Final Metadata Analysis for LLM Digest

## Current Size: 107KB per video × 31 videos = 3.3MB ❌

## What the LLM Actually Needs for Classification

### ✅ KEEP (Essential):
1. **video_id** - identifier
2. **duration_seconds** - for timing calculations
3. **Key speech quotes** (first 5-10 dialogue lines) - for content matching
4. **Overall visual description** - aggregated from timeline, not per-frame
5. **Location hints** - extracted from scenes (bedroom, car, hallway, etc.)
6. **Activity summary** - what's happening (packing, talking, eating, etc.)
7. **Person presence** - is someone visible? talking to camera?
8. **Speech vs silent** - has_speech boolean

**Target size: ~1-2KB per video**

### ❌ REMOVE (Unnecessary for classification):

1. **Per-frame technical data**:
   - `blur_score`, `edge_density`, `brightness` per frame
   - `is_blurry` per frame
   - Camera angles per frame
   - Shot types per frame

2. **Full timeline (25 keyframes × 500 bytes = 12KB)**:
   - Keep only 3-4 representative descriptions
   - Don't need timestamp precision for classification

3. **Word-level transcription**:
   - Don't need word timing (`words` array with start/end per word)
   - Keep only sentence-level text

4. **Empty/null analysis fields**:
   - `roll_type: null`, `importance_score: null`, etc.
   - These are outputs, not inputs

5. **Metadata fields not used in classification**:
   - `codec`, `bitrate`, `fps` (only matters for XML generation in Step 5b)
   - `source_files` paths

6. **Visual object arrays** (usually empty):
   - `objects: []` rarely populated

---

## Proposed Digest Format (1-2KB)

```json
{
  "video_id": "VID_20240730_011231",
  "duration_seconds": 127,
  
  "speech": {
    "has_speech": true,
    "quotes": [
      "Hey guys, I am not going to keep it like high editing",
      "I cannot believe this when I am saying this but I am going to host it",
      "taking you guys on a journey",
      "this is going to be emotional",
      "I will see you later tomorrow"
    ],
    "language": "en"
  },
  
  "visual": {
    "primary_description": "Person sitting in room with yellow/blue walls, talking to camera. Wearing black jacket. Packed bags visible in background. Indoor bedroom setting.",
    "location": ["bedroom", "indoor", "home"],
    "activities": ["talking", "sitting", "packing preparation"],
    "person_visible": true,
    "looking_at_camera": true,
    "shot_type": "close-up talking head"
  },
  
  "technical": {
    "resolution": "1920x1080",
    "overall_quality": "medium" // derived from avg blur/edge scores
  }
}
```

**Size: ~600-800 bytes** (compressed) or **~1.2KB** (pretty-printed)

---

## Batch System Analysis

### ✅ Advantages:
1. **Fits context**: 10 videos × 1.2KB = 12KB (vs 10 × 107KB = 1MB)
2. **Faster processing**: Parallel batches
3. **Prevents token limit errors**

### ❌ Disadvantages:

#### 1. **Cross-batch confusion**
- Video 9 might be "leaving home"
- Video 11 might be "arriving at hostel"
- If they're in different batches, LLM doesn't see the transition

**Solution:**
- Add "previously classified" context to each batch
- Batch 2 prompt: "Videos 1-10 were classified as: Scene 1 (6 videos), Scene 2 (4 videos)"

#### 2. **Inconsistent classification**
- Batch 1: LLM classifies ambiguous car video as Scene 1 (leaving)
- Batch 2: LLM classifies similar car video as Scene 2 (arriving)
- No consistency guarantee across batches

**Solution:**
- Use same LLM temperature (0.1 = deterministic)
- Include classification criteria in EVERY batch
- Post-process: Check for conflicts, merge similar videos

#### 3. **Optimal batch split**
- Videos aren't sorted by scene initially
- Random split might put all Scene 1 videos in Batch 1, leaving other batches confused

**Solution:**
- Pre-sort by filename timestamp (chronological filming order)
- This naturally groups related content

#### 4. **Scene transition videos**
- Car ride could be "end of Scene 1" OR "start of Scene 2"
- Batch boundary might split context

**Solution:**
- Allow videos to be classified as "Transition: Scene 1→2"
- Post-process: Place transitions at scene boundaries

---

## How to Relate Batches Together

### **Strategy 1: Sequential Context Passing**

```
Batch 1 (videos 1-10):
→ Output: 6 × Scene 1, 3 × Scene 2, 1 × Scene 3

Batch 2 (videos 11-20):
Prompt includes: "Previously: Scene 1 has 6 videos, Scene 2 has 3 videos, Scene 3 has 1 video"
→ Output: 2 × Scene 1, 5 × Scene 2, 3 × Scene 3

Batch 3 (videos 21-30):
Prompt includes: "Previously: Scene 1 has 8 videos, Scene 2 has 8 videos, Scene 3 has 4 videos"
→ Output: 0 × Scene 1, 2 × Scene 2, 7 × Scene 3, 1 × Scene 4
```

**Advantage**: LLM sees running totals
**Disadvantage**: Serial processing (can't parallelize)

---

### **Strategy 2: Independent + Post-Merge** ✅ RECOMMENDED

```
Batch 1 (videos 1-10)  → [Scene assignments]
Batch 2 (videos 11-20) → [Scene assignments]  ← PARALLEL
Batch 3 (videos 21-31) → [Scene assignments]

Post-process:
1. Collect all assignments
2. Check for conflicts (e.g., same type video in different scenes)
3. Apply consistency rules:
   - All "bedroom talking" videos → Scene 1
   - All "car" videos → transition between Scene 1 and 2
   - All "room tour" videos → Scene 2
4. Fix outliers using keywords
```

**Advantage**: Parallel processing (3x faster)
**Disadvantage**: Need post-processing logic

---

### **Strategy 3: Two-Phase Classification**

**Phase 1: Batch classify (parallel)**
- Classify each video independently
- Don't worry about consistency

**Phase 2: Global refinement (single call)**
- Input: All 31 videos with their tentative scenes
- LLM task: "Fix any misclassifications. Output only the video_ids that need to change scene."
- Output: `{VID_135226: "Scene 1 → Scene 4", VID_144828: "Scene 2 → Scene 1"}`

**Advantage**: Best of both worlds (speed + consistency)
**Disadvantage**: Extra LLM call

---

## Recommendation

**Use Strategy 3 (Two-Phase) with Digest Metadata:**

1. Create Step 4d: Extract digest (1.2KB per video)
2. Pass 1: Batch classify in parallel (3 batches of 10)
3. Pass 2: Single refinement call with all 31 classifications
4. Pass 3: Order within each scene (4 small calls)
5. Generate EDL with timing

**Total LLM calls**: 3 (classify) + 1 (refine) + 4 (order) = **8 calls**
**Total context**: ~40KB max per call
**Reliability**: High (parallel + refinement catches errors)
