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
    task: str = Field(default="transcribe", description="Task: transcribe or translate")
    device: str = Field(default="cuda", description="Device: cuda or cpu")
    compute_type: str = Field(default="float16", description="Compute type: float16, int8, or float32")
    word_timestamps: bool = Field(default=True, description="Generate word-level timestamps")


class PipelineConfig(BaseModel):
    """Main pipeline configuration."""
    input_folder: Path
    script_path: Optional[Path] = None
    output_folder: Optional[Path] = None
    project_name: str = Field(default="AiEditor", description="Project name for output folder")
    audio_config: AudioConfig = Field(default_factory=AudioConfig)
    whisper_config: WhisperConfig = Field(default_factory=WhisperConfig)
    video_extensions: list[str] = Field(default=[".mp4", ".mov", ".avi", ".mkv"])
    overwrite: bool = Field(default=False, description="Overwrite existing files")
    
    # Computed paths (will be set in __init__)
    audio_folder: Path = None  # type: ignore
    transcription_folder: Path = None  # type: ignore
    metadata_folder: Path = None  # type: ignore
    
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
        
        # Create directories
        self.output_folder.mkdir(parents=True, exist_ok=True)
        self.audio_folder.mkdir(parents=True, exist_ok=True)
        self.transcription_folder.mkdir(parents=True, exist_ok=True)
        self.metadata_folder.mkdir(parents=True, exist_ok=True)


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
