"""Configuration management for the Semantic Montage Engine."""

from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field


class AudioConfig(BaseModel):
    """Audio extraction configuration."""
    sample_rate: int = Field(default=16000, description="Audio sample rate in Hz")
    channels: int = Field(default=1, description="Number of audio channels (1=mono, 2=stereo)")
    format: str = Field(default="wav", description="Audio output format")
    codec: str = Field(default="pcm_s16le", description="Audio codec")


class WhisperConfig(BaseModel):
    """Whisper transcription configuration."""
    model_size: str = Field(default="base", description="Whisper model size: tiny, base, small, medium, large")
    language: Optional[str] = Field(default=None, description="Language code (None for auto-detect)")
    language_pool: list[str] = Field(default=["en", "hi", "te"], description="Common languages to consider for detection")
    task: str = Field(default="transcribe", description="Task: transcribe or translate")
    device: str = Field(default="cuda", description="Device: cuda or cpu")
    compute_type: str = Field(default="float16", description="Compute type: float16, int8, or float32")
    word_timestamps: bool = Field(default=True, description="Generate word-level timestamps")


class KeyframeConfig(BaseModel):
    """Keyframe extraction and scene detection configuration."""
    # Frame extraction settings
    interval_fps: float = Field(default=0.4, description="Frames per second for interval extraction (0.4 = every 2.5s)")
    scene_threshold: float = Field(default=30.0, description="Histogram difference threshold for scene change detection")
    min_frame_gap: float = Field(default=1.0, description="Minimum seconds between extracted frames")
    max_frames_per_video: int = Field(default=25, description="Maximum frames to extract per video")
    
    # Storage settings
    jpeg_quality: int = Field(default=85, description="JPEG compression quality (50-100)")
    cleanup_temp: bool = Field(default=True, description="Automatically delete temp frames after processing")
    
    # CLIP categories - ONLY what CLIP can visually detect
    # Note: Audio quality, pacing, engagement, narrative flow will be analyzed by LLM in Step 5
    categories: dict[str, list[str]] = Field(default_factory=lambda: {
        # People & presence (CLIP detects well)
        "people": [
            "person visible", "multiple people", "no people visible",
            "person facing camera", "person looking away", "side profile",
            "group of people", "crowd"
        ],
        # Actions & activities (CLIP detects well)
        "actions": [
            "speaking to camera", "talking", "gesturing with hands",
            "pointing at something", "writing", "reading",
            "typing on keyboard", "using phone", "holding object",
            "walking", "sitting", "standing", "lying down",
            "working on computer", "presenting", "demonstrating",
            "eating", "drinking", "cooking",
            "exercising", "dancing", "playing instrument",
            "drawing", "painting", "crafting"
        ],
        # Facial expressions (CLIP can detect basic ones)
        "expressions": [
            "smiling", "laughing", "serious expression",
            "surprised face", "thinking pose", "concentrated look",
            "happy expression", "sad face", "angry expression",
            "confused look", "excited face", "neutral expression"
        ],
        # Indoor environments (CLIP detects well)
        "indoor_spaces": [
            "bedroom", "living room", "kitchen", "bathroom",
            "office", "workspace", "studio", "classroom",
            "hallway"
        ],
        # Outdoor environments (CLIP detects well)
        "outdoor_spaces": [
            "outdoor scene", "street", "park", "garden",
            "parking lot", "building exterior", "balcony",
            "natural landscape", "urban environment"
        ],
        # Shot composition (CLIP understands framing)
        "shot_types": [
            "close-up shot", "extreme close-up", "medium shot",
            "wide shot", "extreme wide shot"
        ],
        # Objects - electronics (CLIP detects well)
        "electronics": [
            "laptop computer", "desktop computer", "computer screen visible",
            "phone in hand", "tablet device", "camera",
            "television", "monitor", "keyboard", "mouse",
            "headphones"
        ],
        # Objects - furniture (CLIP detects well)
        "furniture": [
            "desk", "table", "chair", "bed visible",
            "sofa", "shelves", "cabinet"
        ],
        # Objects - common items (CLIP detects well)
        "items": [
            "books visible", "papers or documents", "bag or backpack",
            "bottle", "cup or mug", "food visible",
            "clothes hanging", "mirror", "clock",
            "plant or flowers", "picture frame", "lamp",
            "pen or pencil", "notebook", "whiteboard",
            "musical instrument", "art supplies"
        ],
        # Content type (CLIP can infer from visual style)
        "content_type": [
            "tutorial content", "vlog style", "review content",
            "demonstration", "interview", "presentation",
            "product showcase", "unboxing",
            "cooking show", "fitness instruction", "makeup tutorial",
            "travel content", "gaming content"
        ],
        # B-roll shot types (CLIP understands composition)
        "broll_types": [
            "establishing shot", "detail shot", "cutaway shot",
            "insert shot", "montage sequence",
            "text overlay", "logo visible", "brand visible"
        ],
        # Lighting (CLIP detects well)
        "lighting": [
            "well lit", "bright lighting", "dim lighting", "dark scene",
            "natural light", "artificial light", "backlit"
        ],
        # Screen content (CLIP can read)
        "screen_content": [
            "text on screen", "code visible", "website visible",
            "application interface", "presentation slides", "document visible"
        ],
        # Camera movement (CLIP can detect some)
        "camera": [
            "static camera", "camera moving", "panning shot",
            "zooming in", "zooming out"
        ],
        # Environment details (CLIP detects well)
        "details": [
            "cluttered space", "organized space", "minimal background",
            "busy background", "clean environment", "messy environment"
        ]
    })
    
    confidence_threshold: float = Field(default=0.23, description="Minimum confidence to include CLIP tag")
    
    # Output optimization
    save_embeddings: bool = Field(default=False, description="Save 512-dim embeddings (makes files large)")
    max_tags_per_frame: int = Field(default=8, description="Maximum tags to keep per frame")
    compact_json: bool = Field(default=False, description="Use compact JSON format (single line)")


class PipelineConfig(BaseModel):
    """Main pipeline configuration."""
    input_folder: Path
    script_path: Optional[Path] = None
    output_folder: Optional[Path] = None
    project_name: str = Field(default="AiEditor", description="Project name for output folder")
    audio_config: AudioConfig = Field(default_factory=AudioConfig)
    whisper_config: WhisperConfig = Field(default_factory=WhisperConfig)
    keyframe_config: KeyframeConfig = Field(default_factory=KeyframeConfig)
    video_extensions: list[str] = Field(default=[".mp4", ".mov", ".avi", ".mkv"])
    overwrite: bool = Field(default=False, description="Overwrite existing files")
    
    # Computed paths (will be set in __init__)
    audio_folder: Path = None  # type: ignore
    transcription_folder: Path = None  # type: ignore
    metadata_folder: Path = None  # type: ignore
    visual_tags_folder: Path = None  # type: ignore
    final_metadata_folder: Path = None  # type: ignore
    
    def __init__(self, **data):
        super().__init__(**data)
        
        # Ensure paths are Path objects
        self.input_folder = Path(self.input_folder)
        if self.script_path:
            self.script_path = Path(self.script_path)
        
        # Set output folder structure: input_folder/.AiEditor/
        if self.output_folder is None:
            self.output_folder = self.input_folder / f".{self.project_name}"
        else:
            self.output_folder = Path(self.output_folder)
        
        # Create organized subfolders
        self.audio_folder = self.output_folder / "audio"
        self.transcription_folder = self.output_folder / "transcriptions"
        self.metadata_folder = self.output_folder / "metadata"
        self.visual_tags_folder = self.output_folder / "visual_tags"
        self.final_metadata_folder = self.output_folder / "final_metadata"
        
        # Create directories with proper permissions
        try:
            self.output_folder.mkdir(parents=True, exist_ok=True)
            self.audio_folder.mkdir(parents=True, exist_ok=True)
            self.transcription_folder.mkdir(parents=True, exist_ok=True)
            self.metadata_folder.mkdir(parents=True, exist_ok=True)
            self.visual_tags_folder.mkdir(parents=True, exist_ok=True)
            self.final_metadata_folder.mkdir(parents=True, exist_ok=True)
            
            # Create a README in the output folder for documentation
            readme_path = self.output_folder / "README.md"
            if not readme_path.exists():
                readme_content = f"""# {self.project_name} - Processing Output

This folder contains all processed files from the Semantic Montage Engine.

## Structure

- `audio/` - Extracted audio files (.wav)
- `transcriptions/` - Transcription JSON files with timestamps
- `metadata/` - Summary files and project metadata
- `visual_tags/` - Visual embeddings and tags (Step 3)
- `final_metadata/` - Combined audio + visual metadata for LLM (Step 6)

## Generated

- Created: {Path.cwd()}
- Input Source: {self.input_folder}

## Safe to Delete

This entire folder can be safely deleted to free up space or start fresh.
The original video files in the parent directory are never modified.
"""
                with open(readme_path, 'w', encoding='utf-8') as f:
                    f.write(readme_content)
        except Exception as e:
            raise RuntimeError(f"Failed to create output directories: {e}")


class Config:
    """Global configuration singleton."""
    _instance: Optional[PipelineConfig] = None
    
    @classmethod
    def set(cls, config: PipelineConfig):
        """Set the global configuration."""
        cls._instance = config
    
    @classmethod
    def get(cls) -> PipelineConfig:
        """Get the global configuration."""
        if cls._instance is None:
            raise RuntimeError("Configuration not initialized. Call Config.set() first.")
        return cls._instance
