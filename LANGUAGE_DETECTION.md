# Language Detection Strategy

## Overview
The Step 2 transcription system uses a **language pool constraint** approach to prevent false language detection. Whisper will be forced to use languages from your specified pool, eliminating false positives like Spanish, Norwegian, Turkish for English/Hindi/Telugu content.

## How It Works

### The Problem
- Whisper auto-detection can confuse short clips or poor audio
- Without constraints, it may detect **99+ languages** (Spanish, Nynorsk, Turkish, etc.)
- Short clips (<10s) are especially prone to false detection

### The Solution
1. **Define Language Pool**: Specify 2-5 languages you actually use (default: `en`, `hi`, `te`)
2. **Detect Primary Language**: Analyze longest clips (>10s) to find most common language from pool
3. **Force Constrained Transcription**: Use detected language (or first in pool) for ALL clips
4. **Result**: Whisper will transcribe using only languages from your pool

## Key Features

### 1. **Language Pool** (Forced Constraint)
- Default pool: `English (en)`, `Hindi (hi)`, `Telugu (te)`
- System **forces** Whisper to use one of these languages
- **Eliminates false positives** from rare languages completely

### 2. **Primary Language Detection**
- Analyzes **longest clips first** (>10 seconds)
- Detects most common language from the pool
- Uses this for **all transcriptions** (short and long clips)

### 3. **Multi-Language Support**
- If you have multiple languages, add them ALL to the pool
- Each clip will be transcribed with the detected primary language
- Future Step 6 LLM will handle language switching within videos

## Usage

### Default (English, Hindi, Telugu):
```bash
python run.py --input "./videos" --step 2
```

### Custom Language Pool:
```bash
# Add Tamil and Malayalam
python run.py --input "./videos" --step 2 --language-pool "en,hi,te,ta,ml"

# Add Spanish
python run.py --input "./videos" --step 2 --language-pool "en,es,hi"
```

### Force Single Language:
```bash
# Override auto-detection
python run.py --input "./videos" --step 2 --language en
```

## Language Codes

Common Indian languages:
- `en` - English
- `hi` - Hindi  
- `te` - Telugu
- `ta` - Tamil
- `ml` - Malayalam
- `kn` - Kannada
- `mr` - Marathi
- `gu` - Gujarati
- `bn` - Bengali
- `pa` - Punjabi

Other common languages:
- `es` - Spanish
- `fr` - French
- `de` - German
- `zh` - Chinese
- `ja` - Japanese
- `ko` - Korean

## Output Format

Each transcription JSON now includes:

```json
{
  "file_id": "abc123...",
  "language": "en",
  "is_multilingual": true,
  "detected_languages": ["en", "hi"],
  "language_hint_used": "en",
  "segments": [
    {
      "id": 0,
      "language": "en",
      "text": "Hello, how are you?",
      "words": [...]
    },
    {
      "id": 1,
      "language": "hi",
      "text": "मैं ठीक हूँ",
      "words": [...]
    }
  ]
}
```

## Benefits

1. **Accuracy**: Language pool eliminates false positives (e.g., Norwegian, Korean for English)
2. **Short Clips**: Primary language hints improve detection on <10s clips
3. **Multi-language**: Properly handles code-switching within videos
4. **Flexible**: Easy to customize pool for your content
5. **Future-proof**: Step 6 LLM will use visual context to resolve remaining ambiguities

## How It Works

```
Step 1: Analyze Long Clips (>10s)
   ↓
Step 2: Filter to Language Pool
   ↓
Step 3: Detect Primary Language (Most common)
   ↓
Step 4: Transcribe All Clips
   ├─ Short clips: Use primary language hint
   └─ Long clips: Auto-detect per segment
   ↓
Step 5: Tag Multi-language Videos
   ↓
Step 6: (Future) LLM combines with visual context
```

## Troubleshooting

### Wrong Language Detected?
1. Add the correct language to `--language-pool`
2. Use `--language XX` to force a specific language
3. Check if video has multiple languages (look for `is_multilingual: true`)

### Short Clips Always Wrong?
- Ensure you have some longer clips (>10s) in the same batch
- Or use `--language XX` to specify explicitly
- Remember: Step 6 LLM will refine with visual context

### Language Not in Pool?
- Add it with `--language-pool "en,hi,te,your_lang"`
- Find language codes: https://en.wikipedia.org/wiki/List_of_ISO_639-1_codes
