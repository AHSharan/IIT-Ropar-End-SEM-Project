"""Configuration management for the AI Video Editor Pipeline."""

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


class VisionModelConfig(BaseModel):
    """Vision model configuration for Step 3."""
    model_type: str = Field(default="qwen2vl", description="Vision model type: 'qwen2vl' or 'nvidia'")
    # Qwen2-VL settings
    qwen_model_name: str = Field(default="Qwen/Qwen2-VL-2B-Instruct", description="Qwen2-VL model ID")
    use_quantization: bool = Field(default=True, description="Use 4-bit quantization for Qwen2-VL")
    # NVIDIA API settings
    nvidia_api_key: Optional[str] = Field(default=None, description="NVIDIA API key for cloud inference")
    nvidia_model_name: str = Field(default="meta/llama-3.2-90b-vision-instruct", description="NVIDIA model name")


class LLMConfig(BaseModel):
    """LLM configuration for Step 4c summarization."""
    model: str = Field(default="deepseek-ai/deepseek-r1", description="LLM model for video summarization")
    base_url: str = Field(default="https://integrate.api.nvidia.com/v1", description="API base URL")
    api_key: Optional[str] = Field(default=None, description="NVIDIA API key (or set NVIDIA_API_KEY env var)")
    temperature: float = Field(default=0.6, description="Sampling temperature (0.0-1.0)")
    top_p: float = Field(default=0.7, description="Top-p sampling parameter")
    max_tokens: int = Field(default=4096, description="Maximum tokens in response")


class KeyframeConfig(BaseModel):
    """Keyframe extraction and VLM analysis configuration."""
    # Frame extraction settings
    interval_fps: float = Field(default=0.4, description="Frames per second for interval extraction (0.4 = every 2.5s)")
    scene_threshold: float = Field(default=0.5, description="Bhattacharyya threshold for scene detection (0.0-1.0)")
    motion_threshold: float = Field(default=5.0, description="Motion sensitivity for adaptive sampling")
    min_frame_gap: float = Field(default=0.5, description="Minimum seconds between frames during motion")
    max_frame_gap: float = Field(default=3.0, description="Maximum seconds between frames during static scenes")
    max_frames_per_video: int = Field(default=50, description="Maximum frames to extract per video")
    adaptive_mode: bool = Field(default=True, description="Enable adaptive motion-based sampling")
    
    # Storage settings
    jpeg_quality: int = Field(default=85, description="JPEG compression quality (50-100)")
    cleanup_temp: bool = Field(default=True, description="Automatically delete temp frames after processing")
    
    # Legacy CLIP categories (kept for backwards compatibility - not used with Qwen2-VL)
    categories: dict[str, list[str]] = Field(default_factory=lambda: {
        # Legacy categories - kept for reference only
        "shot_types": [
            "close-up", "medium-shot", "wide-shot", "extreme-close-up", "extreme-wide-shot"
        ],
        "camera_angles": [
            "eye-level", "high-angle", "low-angle", "birds-eye", "dutch-angle"
        ],
        "camera_movement": [
            "static", "panning", "tilting", "tracking", "handheld", "gimbal"
        ]
    })
    
    # VLM Analysis settings (legacy - not actively used)
    confidence_threshold: float = Field(default=0.23, description="Legacy CLIP confidence threshold (not used)")
    max_tags_per_frame: int = Field(default=8, description="Legacy max tags setting (not used)")
    
    # Output optimization
    save_embeddings: bool = Field(default=False, description="Save embeddings (currently disabled)")
    compact_json: bool = Field(default=False, description="Use compact JSON format (single line)")
    
    # Parallel processing
    max_workers: int = Field(default=2, description="Max parallel workers for VLM analysis (1-3 recommended)")


class PipelineConfig(BaseModel):
    """Main pipeline configuration."""
    input_folder: Path
    script_path: Optional[Path] = None
    output_folder: Optional[Path] = None
    project_name: str = Field(default="AiEditor", description="Project name for output folder")
    audio_config: AudioConfig = Field(default_factory=AudioConfig)
    whisper_config: WhisperConfig = Field(default_factory=WhisperConfig)
    vision_config: VisionModelConfig = Field(default_factory=VisionModelConfig)
    keyframe_config: KeyframeConfig = Field(default_factory=KeyframeConfig)
    llm_config: LLMConfig = Field(default_factory=LLMConfig)
    video_extensions: list[str] = Field(default=[".mp4", ".mov", ".avi", ".mkv"])
    overwrite: bool = Field(default=False, description="Overwrite existing files")
    
    # Computed paths (will be set in __init__)
    audio_folder: Path = None  # type: ignore
    transcription_folder: Path = None  # type: ignore
    metadata_folder: Path = None  # type: ignore
    visual_tags_folder: Path = None  # type: ignore
    final_metadata_folder: Path = None  # type: ignore
    compressed_metadata_folder: Path = None  # type: ignore
    llm_summaries_folder: Path = None  # type: ignore
    transcripts_folder: Path = None  # type: ignore
    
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
        self.compressed_metadata_folder = self.output_folder / "compressed_metadata"
        self.llm_summaries_folder = self.output_folder / "llm_summaries"
        self.transcripts_folder = self.output_folder / "transcripts"
        
        # Create directories with proper permissions
        try:
            self.output_folder.mkdir(parents=True, exist_ok=True)
            self.audio_folder.mkdir(parents=True, exist_ok=True)
            self.transcription_folder.mkdir(parents=True, exist_ok=True)
            self.metadata_folder.mkdir(parents=True, exist_ok=True)
            self.visual_tags_folder.mkdir(parents=True, exist_ok=True)
            self.final_metadata_folder.mkdir(parents=True, exist_ok=True)
            self.compressed_metadata_folder.mkdir(parents=True, exist_ok=True)
            self.llm_summaries_folder.mkdir(parents=True, exist_ok=True)
            self.transcripts_folder.mkdir(parents=True, exist_ok=True)
            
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
    max_workers: int = Field(default=2, description="Max parallel workers for VLM analysis (1-3 recommended)")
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
