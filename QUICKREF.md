# Quick Reference - Semantic Montage Engine

## Setup (First Time)

```powershell
.\setup.ps1
```

## Daily Use

```powershell
# Activate environment
.\activate.ps1

# Basic usage
python src/main.py --input C:\Videos\MyProject --script C:\Videos\script.txt

# With options
python src/main.py -i C:\Videos\MyProject -s C:\Videos\script.txt --whisper-model medium --device cuda
```

## Common Commands

| Command | Description |
|---------|-------------|
| `python src/main.py --help` | Show all options |
| `python src/main.py -i videos/` | Process videos folder |
| `python src/main.py -i videos/ --step 1` | Run Step 1 only |
| `python src/main.py -i videos/ --step 2` | Run Step 2 only |
| `python src/main.py -i videos/ --overwrite` | Overwrite existing files |
| `python src/main.py -i videos/ -v` | Verbose output |
| `python create_test_data.py` | Create test folder |

## Options Quick Reference

| Option | Values | Default |
|--------|--------|---------|
| `--input` | folder path | required |
| `--script` | file path | optional |
| `--output` | folder path | input folder |
| `--step` | 1, 2 | all |
| `--whisper-model` | tiny, base, small, medium, large | base |
| `--device` | cuda, cpu | cuda |
| `--language` | en, es, fr, etc. | auto |
| `--overwrite` | flag | false |
| `--verbose` | flag | false |

## Whisper Models

| Model | VRAM | Speed | Quality |
|-------|------|-------|---------|
| tiny | 1GB | ⚡⚡⚡⚡⚡ | ⭐⭐ |
| base | 1GB | ⚡⚡⚡⚡ | ⭐⭐⭐ |
| small | 2GB | ⚡⚡⚡ | ⭐⭐⭐⭐ |
| medium | 5GB | ⚡⚡ | ⭐⭐⭐⭐⭐ |
| large | 10GB | ⚡ | ⭐⭐⭐⭐⭐⭐ |

## Output Files

```
MyProject/
├── video1.mp4                          # Original
├── video1_audio.wav                    # Step 1
├── video1_audio_transcription.json     # Step 2
├── step1_summary.json                  # Summary
└── step2_summary.json                  # Summary
```

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "FFmpeg not found" | Install FFmpeg, add to PATH |
| "CUDA out of memory" | Use `--device cpu` or smaller model |
| "No videos found" | Check file extensions (.mp4, .mov, etc.) |
| Import errors | Run `pip install -r requirements.txt` |

## Project Structure

```
AiEditor/
├── src/               # Source code
│   ├── main.py       # Entry point
│   ├── config.py     # Configuration
│   ├── utils/        # Utilities
│   └── pipeline/     # Processing steps
├── setup.ps1         # Setup script
├── requirements.txt  # Dependencies
└── README.md         # Documentation
```

## Current Status

✅ **Phase One Complete** (Steps 1-2)
- Video ingestion
- Audio extraction
- Transcription with timestamps

🚧 **Coming Soon**
- Step 3: Visual tagging (CLIP)
- Step 4: Metadata finalization
- Step 5: Manifest generation
- Step 6: A-roll/B-roll classification
- Step 7: Script generation

## Support

- 📖 README.md - Project overview
- 📚 USAGE.md - Detailed examples
- 👨‍💻 DEVELOPER.md - Development guide
- 📊 STATUS.md - Project status
