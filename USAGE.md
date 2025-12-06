# Example Usage Guide for Semantic Montage Engine

## Quick Start

### 1. Setup (First Time Only)

```powershell
# Run the setup script
.\setup.ps1

# This will:
# - Create a virtual environment
# - Install all dependencies
# - Check for Python and FFmpeg
```

### 2. Activate Virtual Environment

```powershell
.\activate.ps1
# OR
.\venv\Scripts\Activate.ps1
```

### 3. Run the Pipeline

```powershell
# Full pipeline (Steps 1 & 2)
python src/main.py --input "C:\Videos\MyProject" --script "C:\Videos\script.txt"

# With custom Whisper model
python src/main.py --input "C:\Videos\MyProject" --whisper-model medium --device cuda

# Only Step 1 (Audio Extraction)
python src/main.py --input "C:\Videos\MyProject" --step 1

# Only Step 2 (Transcription)
python src/main.py --input "C:\Videos\MyProject" --step 2
```

## Command Line Options

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--input` | `-i` | Input folder with videos (required) | - |
| `--script` | `-s` | Script file path (optional) | None |
| `--output` | `-o` | Output folder | Same as input |
| `--step` | - | Run specific step (1 or 2) | All steps |
| `--whisper-model` | - | Whisper model size | `base` |
| `--device` | - | Device (cuda/cpu) | `cuda` |
| `--language` | - | Language code (en, es, etc.) | Auto-detect |
| `--overwrite` | - | Overwrite existing files | False |
| `--verbose` | `-v` | Verbose logging | False |

## Whisper Model Sizes

| Model | Parameters | Speed | Quality | VRAM |
|-------|------------|-------|---------|------|
| tiny | 39M | Fastest | Low | ~1GB |
| base | 74M | Fast | Good | ~1GB |
| small | 244M | Medium | Better | ~2GB |
| medium | 769M | Slow | Great | ~5GB |
| large | 1550M | Slowest | Best | ~10GB |

## Example Scenarios

### Scenario 1: Basic Video Processing

```powershell
# You have a folder with .mp4 files and a script
python src/main.py --input "C:\Projects\Video1" --script "C:\Projects\Video1\script.txt"
```

**Output:**
- `*_audio.wav` - Extracted audio files
- `*_transcription.json` - Transcription with timestamps
- `step1_summary.json` - Step 1 results
- `step2_summary.json` - Step 2 results
- `script_flattened.txt` - Processed script

### Scenario 2: High-Quality Transcription

```powershell
# Use larger model for better accuracy
python src/main.py --input "C:\Projects\Video1" --whisper-model large --device cuda
```

### Scenario 3: CPU-Only Processing

```powershell
# If you don't have a GPU
python src/main.py --input "C:\Projects\Video1" --whisper-model tiny --device cpu
```

### Scenario 4: Re-run Specific Step

```powershell
# Audio extraction only (if you already have transcriptions)
python src/main.py --input "C:\Projects\Video1" --step 1

# Transcription only (if you already have audio files)
python src/main.py --input "C:\Projects\Video1" --step 2 --overwrite
```

### Scenario 5: Spanish Content

```powershell
# Specify language for better accuracy
python src/main.py --input "C:\Projects\Spanish" --language es --whisper-model medium
```

## Output Structure

After running the pipeline, your folder will look like:

```
MyProject/
├── video1.mp4
├── video1_audio.wav              # Step 1: Extracted audio
├── video1_audio_transcription.json  # Step 2: Transcription
├── video2.mp4
├── video2_audio.wav
├── video2_audio_transcription.json
├── script.txt                     # Your original script
├── script_flattened.txt          # Flattened script
├── step1_summary.json            # Step 1 summary
└── step2_summary.json            # Step 2 summary
```

## Transcription JSON Format

```json
{
  "file_id": "abc123...",
  "audio_path": "C:\\Videos\\video1_audio.wav",
  "language": "en",
  "duration": 120.5,
  "text": "Full transcription text...",
  "segments": [
    {
      "id": 0,
      "start": 0.0,
      "end": 5.5,
      "text": "Hello world",
      "words": [
        {"word": "Hello", "start": 0.0, "end": 0.5},
        {"word": "world", "start": 0.6, "end": 1.0}
      ]
    }
  ],
  "visual_tags": {}
}
```

## Troubleshooting

### Issue: "FFmpeg not found"

**Solution:** Install FFmpeg
- Download from: https://ffmpeg.org/download.html
- Add to PATH environment variable

### Issue: "CUDA out of memory"

**Solution:** Use smaller model or CPU
```powershell
python src/main.py --input "..." --whisper-model tiny --device cpu
```

### Issue: "No video files found"

**Solution:** Check file extensions
- Supported: .mp4, .mov, .avi, .mkv
- Ensure files are in the input folder

### Issue: Import errors

**Solution:** Ensure virtual environment is activated
```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Performance Tips

1. **Use GPU**: CUDA is 10-20x faster than CPU
2. **Model Selection**: Start with `base`, upgrade if accuracy is insufficient
3. **Batch Processing**: Process multiple videos in one run
4. **Disk Space**: Ensure sufficient space for .wav files (can be large)

## Next Steps

After completing Steps 1 & 2, you'll have:
- ✓ Audio extracted from all videos
- ✓ Word-level transcriptions
- ✓ Structured JSON metadata

**Coming in Phase Two:**
- Step 3: Visual tagging with CLIP
- Step 4: Metadata finalization
- Step 5: Manifest generation
- Step 6: A-roll/B-roll classification
- Step 7: Script generation (if needed)
