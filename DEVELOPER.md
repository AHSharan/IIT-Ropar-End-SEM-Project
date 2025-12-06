# Developer Guide - Semantic Montage Engine

## Project Architecture

### Directory Structure

```
AiEditor/
├── src/                          # Source code
│   ├── __init__.py              # Package initialization
│   ├── main.py                  # CLI entry point
│   ├── config.py                # Configuration management
│   ├── utils/                   # Utility modules
│   │   ├── __init__.py
│   │   ├── logger.py            # Logging setup
│   │   ├── file_utils.py        # File operations
│   │   └── hash_utils.py        # Hash generation
│   └── pipeline/                # Pipeline modules
│       ├── __init__.py
│       ├── step1_ingestion.py   # Video ingestion
│       └── step2_transcription.py # Audio transcription
├── requirements.txt             # Python dependencies
├── setup.ps1                    # Setup script
├── activate.ps1                 # Quick activation
├── create_test_data.py          # Test data generator
├── README.md                    # Project overview
├── USAGE.md                     # Usage examples
├── STATUS.md                    # Development status
└── DEVELOPER.md                 # This file
```

## Module Documentation

### config.py

**Purpose**: Centralized configuration management using Pydantic.

**Key Classes**:
- `AudioConfig`: Audio extraction settings
- `WhisperConfig`: Whisper transcription settings
- `PipelineConfig`: Main pipeline configuration
- `Config`: Global singleton for accessing configuration

**Usage**:
```python
from config import Config, PipelineConfig

config = PipelineConfig(input_folder="videos/")
Config.set(config)

# Access anywhere
cfg = Config.get()
print(cfg.whisper_config.model_size)
```

### utils/logger.py

**Purpose**: Structured logging with Rich formatting.

**Functions**:
- `setup_logger()`: Initialize logger with console/file handlers
- `get_logger()`: Get existing logger instance

**Usage**:
```python
from utils import setup_logger, get_logger

logger = setup_logger(level=logging.INFO)
logger.info("Processing started")
```

### utils/file_utils.py

**Purpose**: File system operations.

**Functions**:
- `find_videos()`: Find all video files in folder
- `ensure_directory()`: Create directory if doesn't exist
- `get_output_path()`: Generate output file paths
- `read_script()`: Read and flatten script files

### utils/hash_utils.py

**Purpose**: Generate unique file identifiers.

**Functions**:
- `generate_file_id()`: SHA256 hash of file content
- `generate_quick_id()`: Fast hash based on path/size/mtime

### pipeline/step1_ingestion.py

**Purpose**: Video ingestion and audio extraction.

**Class**: `Step1Ingestion`

**Methods**:
- `run()`: Execute full Step 1 pipeline
- `_find_videos()`: Scan for video files
- `_process_script()`: Process script file
- `_process_videos()`: Process all videos
- `_extract_audio()`: Extract audio using FFmpeg
- `_get_video_metadata()`: Get video properties

**Output**:
- `*_audio.wav`: Extracted audio files
- `step1_summary.json`: Processing summary

### pipeline/step2_transcription.py

**Purpose**: Audio transcription using Whisper.

**Class**: `Step2Transcription`

**Methods**:
- `run()`: Execute full Step 2 pipeline
- `_load_whisper_model()`: Load Whisper model
- `_find_audio_files()`: Find audio files to process
- `_transcribe_audio_files()`: Transcribe all audio
- `_transcribe_single_audio()`: Transcribe one file
- `_format_transcription()`: Format Whisper output

**Output**:
- `*_transcription.json`: Transcription with timestamps
- `step2_summary.json`: Transcription summary

## Adding New Pipeline Steps

### Step Template

Create `src/pipeline/step3_example.py`:

```python
"""Step 3: Example Step Description."""

import logging
from pathlib import Path
from typing import Dict, Optional

from ..config import Config

logger = logging.getLogger("semantic_montage")


class Step3Example:
    """
    Step 3: Example Step
    
    Description of what this step does.
    """
    
    def __init__(self):
        self.config = Config.get()
        self.results = {}
    
    def run(self, previous_results: Optional[Dict] = None) -> Dict:
        """
        Execute Step 3 pipeline.
        
        Args:
            previous_results: Results from previous step
            
        Returns:
            Dictionary with processing results
        """
        logger.info("=" * 60)
        logger.info("STEP 3: EXAMPLE STEP")
        logger.info("=" * 60)
        
        # Your processing logic here
        
        self._save_summary()
        logger.info(f"\n✓ Step 3 complete!")
        return self.results
    
    def _save_summary(self):
        """Save processing summary."""
        # Save results to JSON
        pass
```

### Register in __init__.py

Update `src/pipeline/__init__.py`:

```python
from .step1_ingestion import Step1Ingestion
from .step2_transcription import Step2Transcription
from .step3_example import Step3Example

__all__ = [
    "Step1Ingestion",
    "Step2Transcription",
    "Step3Example",
]
```

### Add to main.py

Update CLI to include new step:

```python
if step is None or step == 3:
    step3 = Step3Example()
    step3_results = step3.run(step2_results)
```

## Configuration Extension

### Adding New Config Section

Edit `src/config.py`:

```python
class NewFeatureConfig(BaseModel):
    """New feature configuration."""
    setting1: str = Field(default="value")
    setting2: int = Field(default=42)


class PipelineConfig(BaseModel):
    # ... existing fields ...
    new_feature_config: NewFeatureConfig = Field(default_factory=NewFeatureConfig)
```

## Testing

### Manual Testing

```powershell
# Create test data
python create_test_data.py

# Add video files to test_data/

# Run pipeline
python src/main.py --input test_data --script test_data/script.txt --verbose
```

### Unit Testing (Future)

Create `tests/` directory:

```
tests/
├── __init__.py
├── test_config.py
├── test_file_utils.py
├── test_step1.py
└── test_step2.py
```

Example test:

```python
import unittest
from pathlib import Path
from src.utils import find_videos

class TestFileUtils(unittest.TestCase):
    def test_find_videos(self):
        videos = find_videos(Path("test_data"), [".mp4"])
        self.assertIsInstance(videos, list)
```

## Performance Optimization

### 1. Audio Extraction

- Use FFmpeg hardware acceleration
- Process videos in parallel (multiprocessing)
- Use lower sample rates if quality permits

### 2. Transcription

- Batch processing for multiple files
- Use smaller Whisper models for speed
- Consider faster-whisper library
- GPU utilization

### 3. Memory Management

- Process files one at a time
- Clear Whisper cache between files
- Use generators for large file lists

## Debugging

### Enable Verbose Logging

```powershell
python src/main.py --input videos --verbose
```

### Check FFmpeg

```powershell
ffmpeg -version
ffprobe -version
```

### Check Whisper/PyTorch

```python
import torch
print(torch.__version__)
print(torch.cuda.is_available())

import whisper
model = whisper.load_model("base")
```

### Common Issues

**Issue**: Import errors  
**Fix**: Activate venv and reinstall
```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Issue**: CUDA out of memory  
**Fix**: Use smaller model or CPU
```powershell
python src/main.py --input videos --whisper-model tiny --device cpu
```

**Issue**: FFmpeg not found  
**Fix**: Install and add to PATH

## Code Style

### Guidelines

1. Use type hints everywhere
2. Follow PEP 8 style guide
3. Document all public functions
4. Use descriptive variable names
5. Keep functions focused and small
6. Handle errors gracefully

### Example

```python
def process_video(
    video_path: Path,
    output_folder: Path,
    overwrite: bool = False
) -> Dict[str, Any]:
    """
    Process a single video file.
    
    Args:
        video_path: Path to video file
        output_folder: Output directory
        overwrite: Whether to overwrite existing files
        
    Returns:
        Dictionary with processing results
        
    Raises:
        FileNotFoundError: If video file doesn't exist
        RuntimeError: If processing fails
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")
    
    try:
        # Processing logic
        result = {"status": "success"}
        return result
    except Exception as e:
        raise RuntimeError(f"Failed to process {video_path}: {e}")
```

## Dependencies

### Core Dependencies

- `click`: CLI framework
- `rich`: Beautiful terminal output
- `pydantic`: Configuration validation
- `ffmpeg-python`: Video/audio processing
- `openai-whisper`: Speech-to-text
- `torch`: ML framework

### Adding New Dependencies

1. Add to `requirements.txt`
2. Document in README.md
3. Update setup instructions if needed

## Contributing

### Workflow

1. Create feature branch
2. Implement changes
3. Test thoroughly
4. Update documentation
5. Submit for review

### Commit Messages

```
feat: Add visual tagging with CLIP
fix: Handle missing audio files gracefully
docs: Update usage examples
refactor: Simplify configuration management
```

## Future Enhancements

### Phase Two (Steps 3-7)

1. **Step 3**: CLIP integration for visual tagging
2. **Step 4**: Metadata finalization
3. **Step 5**: Manifest generation
4. **Step 6**: LLM-based classification
5. **Step 7**: Script generation

### Additional Features

- [ ] Web UI (Flask/FastAPI)
- [ ] Real-time progress API
- [ ] Cloud storage integration (S3, Azure)
- [ ] Distributed processing
- [ ] Timeline preview
- [ ] FCPXML export
- [ ] Premiere Pro integration
- [ ] DaVinci Resolve integration

## Resources

### Documentation

- [FFmpeg](https://ffmpeg.org/documentation.html)
- [Whisper](https://github.com/openai/whisper)
- [Click](https://click.palletsprojects.com/)
- [Rich](https://rich.readthedocs.io/)
- [Pydantic](https://docs.pydantic.dev/)

### Tools

- [PyTorch](https://pytorch.org/)
- [CUDA Toolkit](https://developer.nvidia.com/cuda-toolkit)
- [VS Code](https://code.visualstudio.com/)

---

**Happy Coding!** 🚀
