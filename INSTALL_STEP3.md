# Quick Start: Installing Step 3 Dependencies

## New Dependencies Required

Step 3 adds visual analysis capabilities using CLIP and OpenCV. You need to install:

1. **OpenCV** - Frame extraction and technical analysis
2. **CLIP** - Semantic visual tagging
3. **Pillow** - Image processing
4. **NumPy** - Array operations

## Installation Commands

### Option 1: Install from requirements.txt (Recommended)

```powershell
# In your project directory
pip install -r requirements.txt
```

### Option 2: Install individually

```powershell
# OpenCV for frame extraction
pip install opencv-python

# CLIP for visual analysis (must install from GitHub)
pip install git+https://github.com/openai/CLIP.git

# Image processing
pip install pillow

# NumPy (usually already installed with PyTorch)
pip install numpy
```

## Verify Installation

Run this command to check if everything installed correctly:

```powershell
python -c "import cv2; import clip; import PIL; import numpy; print('✓ All dependencies installed')"
```

## Run Step 3

After installation, you can run Step 3:

```powershell
# Run Step 3 only (assumes Step 1 & 2 already done)
python run.py --input "E:\A_Sharan\Videos\I am MOving out\Video clipsss" --step 3 --device cpu

# Or run full pipeline (Steps 1, 2, and 3)
python run.py --input "E:\A_Sharan\Videos\I am MOving out\Video clipsss" --device cpu
```

## Expected Processing Time

For your 36 videos:
- **Frame Extraction**: ~5 minutes
- **CLIP Analysis**: ~23 minutes (on CPU)
- **Total**: ~28 minutes

## What Gets Created

```
.AiEditor/
├── temp_frames/           (temporary, auto-deleted)
├── visual_tags/          (NEW - visual analysis JSON files)
│   ├── VID_20240730_162143.json
│   ├── VID_20240730_162349.json
│   └── ... (36 files total)
└── metadata/
    └── step3_summary.json (NEW - processing summary)
```

## Troubleshooting

### Error: "Import cv2 could not be resolved"
```powershell
pip install opencv-python
```

### Error: "Import clip could not be resolved"
```powershell
pip install git+https://github.com/openai/CLIP.git
```

### Error: "Import PIL could not be resolved"
```powershell
pip install pillow
```

### Slow processing
This is normal on CPU. CLIP takes 2-3 seconds per frame. To speed up:
- Reduce frames: Edit `src/config.py` → `max_frames_per_video=15`
- Use GPU: `--device cuda` (if available)

## Next Steps

After Step 3 completes:
1. Check `visual_tags/` folder for JSON files
2. Review `step3_summary.json` for processing stats
3. Proceed to Step 4 (Audio-Visual Merger) - Coming soon

## Questions?

See `STEP3_IMPLEMENTATION.md` for detailed documentation.
