# Installation Guide - Semantic Montage Engine

## System Requirements

### Minimum Requirements
- **OS**: Windows 10/11, Linux (Ubuntu 20.04+), macOS 11+
- **RAM**: 16 GB
- **Disk Space**: 50 GB free
- **Python**: 3.8 or higher
- **Internet**: Required for initial setup and LLM API

### Recommended Requirements
- **GPU**: NVIDIA GPU with 6+ GB VRAM (RTX 3060 or better)
- **CUDA**: 11.8 or higher
- **RAM**: 32 GB
- **Storage**: SSD recommended

## Installation Steps

### 1. Install Prerequisites

#### Windows
```powershell
# Install Python 3.8+ from python.org
# Install FFmpeg
winget install FFmpeg
```

#### Linux
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv ffmpeg
```

#### macOS
```bash
brew install python@3.10 ffmpeg
```

### 2. Clone Repository

```bash
git clone <repository_url>
cd AiEditor
```

### 3. Automated Setup (Recommended)

#### Windows
```powershell
.\setup.ps1
```

#### Linux/macOS
```bash
chmod +x setup.sh
./setup.sh
```

This will:
- Create virtual environment
- Install all dependencies
- Download required models
- Verify installation

### 4. Manual Setup (Alternative)

```bash
# Create virtual environment
python -m venv .venv

# Activate environment
# Windows:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download Whisper model
python -c "import whisper; whisper.load_model('base')"
```

## Verify Installation

```bash
# Activate environment
.\activate.ps1  # Windows
source .venv/bin/activate  # Linux/macOS

# Run version check
python src/main.py --help

# Expected output: Help menu with all options
```

## GPU Setup (Optional but Recommended)

### NVIDIA GPU

1. **Install CUDA Toolkit 11.8+**
   - Download from: https://developer.nvidia.com/cuda-downloads

2. **Verify CUDA Installation**
   ```bash
   python -c "import torch; print(torch.cuda.is_available())"
   # Should output: True
   ```

3. **Check GPU**
   ```bash
   python -c "import torch; print(torch.cuda.get_device_name(0))"
   # Should output: Your GPU name
   ```

## API Key Setup (Optional)

The system includes embedded API keys, but you can use your own:

### NVIDIA API Key (for LLM features)
```bash
# Get free key from: https://build.nvidia.com

# Set environment variable
# Windows:
$env:NVIDIA_API_KEY="your_key_here"

# Linux/macOS:
export NVIDIA_API_KEY="your_key_here"

# Or use command-line option:
python src/main.py --nvidia-api-key your_key_here
```

## Test Installation

### Quick Test
```bash
# Create test video folder
mkdir test_videos
# Add some MP4 files to test_videos/

# Run pipeline
python src/main.py --input test_videos
```

### Expected Output
```
╔═══════════════════════════════════════════════════════════╗
║     SEMANTIC MONTAGE ENGINE                               ║
║     AI-Driven Video Automation Pipeline                   ║
╚═══════════════════════════════════════════════════════════╝

STEP 1: INGESTION AND DATA PROCESSING
Found X video files
Processing videos... ━━━━━━━━━━━━━━━━━━━━━━ 100%
✓ Step 1 complete!
...
```

## Troubleshooting

### Issue: FFmpeg not found
**Solution**: 
```bash
# Windows
winget install FFmpeg
# Or download from: https://ffmpeg.org/download.html

# Linux
sudo apt install ffmpeg

# macOS
brew install ffmpeg
```

### Issue: CUDA not detected
**Solution**:
```bash
# Check CUDA installation
nvidia-smi

# Reinstall PyTorch with CUDA
pip uninstall torch torchvision torchaudio
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

### Issue: Out of memory (GPU)
**Solution**:
```bash
# Use CPU mode
python src/main.py --input videos --device cpu

# Or reduce Whisper model size
python src/main.py --input videos --whisper-model tiny
```

### Issue: Permission denied
**Solution**:
```bash
# Windows: Run PowerShell as Administrator
# Linux/macOS:
chmod +x setup.sh
sudo chown -R $USER:$USER .
```

## Dependencies Overview

### Core Libraries
- **torch**: Deep learning framework
- **transformers**: Hugging Face models
- **whisper**: OpenAI speech recognition
- **opencv-python**: Video processing
- **click**: CLI interface
- **rich**: Terminal formatting
- **pydantic**: Configuration validation
- **openai**: LLM API client

### Full List
See `requirements.txt` for complete dependency list with versions.

## Updating

```bash
# Activate environment
.\activate.ps1

# Pull latest changes
git pull

# Update dependencies
pip install -r requirements.txt --upgrade
```

## Uninstallation

```bash
# Remove virtual environment
rm -rf .venv

# Remove downloaded models (optional)
rm -rf ~/.cache/whisper
rm -rf ~/.cache/huggingface
```

## Next Steps

After successful installation:
1. Read [SUBMISSION_README.md](SUBMISSION_README.md) for usage
2. Review [PIPELINE.md](PIPELINE.md) for architecture
3. Run your first pipeline: `python src/main.py --input ./videos`

## Support

For installation issues:
1. Check [STATUS.md](STATUS.md) for known issues
2. Verify all prerequisites are installed
3. Try manual setup if automated setup fails
4. Check GPU compatibility if using CUDA

---

**Installation Time**: ~10-15 minutes (depending on internet speed)  
**Disk Usage**: ~8-10 GB (including models and dependencies)
