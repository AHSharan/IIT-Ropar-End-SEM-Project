"""Step 1: Video Ingestion and Audio Extraction."""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional
import ffmpeg
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from config import Config
from utils import find_videos, generate_file_id, get_output_path, read_script

logger = logging.getLogger("semantic_montage")


class Step1Ingestion:
    """
    Step 1: Ingestion and Data Processing
    
    - Iterate through all videos and create .wav for each file
    - Generate unique file_id (Hash) for every video
    - Flatten script to readable format
    """
    
    def __init__(self):
        self.config = Config.get()
        self.video_files: List[Path] = []
        self.results: Dict[str, Dict] = {}
        self.script_content: Optional[str] = None
    
    def run(self) -> Dict[str, Dict]:
        """
        Execute Step 1 pipeline.
        
        Returns:
            Dictionary mapping file_id to file information
        """
        logger.info("=" * 60)
        logger.info("STEP 1: INGESTION AND DATA PROCESSING")
        logger.info("=" * 60)
        
        # 1. Find video files
        self._find_videos()
        
        # 2. Process script (if provided)
        if self.config.script_path:
            self._process_script()
        
        # 3. Process each video
        self._process_videos()
        
        # 4. Save results summary
        self._save_summary()
        
        logger.info(f"\n✓ Step 1 complete! Processed {len(self.results)} videos")
        return self.results
    
    def _find_videos(self):
        """Find all video files in input folder."""
        logger.info(f"\nScanning folder: {self.config.input_folder}")
        self.video_files = find_videos(
            self.config.input_folder,
            self.config.video_extensions
        )
        
        if not self.video_files:
            raise ValueError(f"No video files found in {self.config.input_folder}")
        
        logger.info(f"Found {len(self.video_files)} video file(s):")
        for video in self.video_files:
            logger.info(f"  - {video.name}")
    
    def _process_script(self):
        """Process and flatten script file."""
        logger.info(f"\nProcessing script: {self.config.script_path}")
        self.script_content = read_script(self.config.script_path)
        
        # Save flattened script to metadata folder
        flattened_path = self.config.metadata_folder / "script_flattened.txt"
        with open(flattened_path, 'w', encoding='utf-8') as f:
            f.write(self.script_content)
        logger.info(f"Flattened script saved to: {flattened_path}")
    
    def _process_videos(self):
        """Process each video: extract audio and generate file_id."""
        logger.info("\nProcessing videos...")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
        ) as progress:
            
            task = progress.add_task(
                "[cyan]Processing videos...",
                total=len(self.video_files)
            )
            
            for video_path in self.video_files:
                progress.update(task, description=f"[cyan]Processing {video_path.name}...")
                
                try:
                    result = self._process_single_video(video_path)
                    self.results[result['file_id']] = result
                    logger.info(f"✓ {video_path.name} -> {result['audio_path'].name}")
                    
                except Exception as e:
                    logger.error(f"✗ Failed to process {video_path.name}: {e}")
                
                progress.update(task, advance=1)
    
    def _process_single_video(self, video_path: Path) -> Dict:
        """
        Process a single video file.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dictionary with processing results
        """
        # Generate unique file_id
        file_id = generate_file_id(video_path)
        
        # Extract audio
        audio_path = self._extract_audio(video_path)
        
        # Get video metadata
        metadata = self._get_video_metadata(video_path)
        
        return {
            'file_id': file_id,
            'video_path': str(video_path.absolute()),
            'audio_path': audio_path,
            'video_name': video_path.name,
            'metadata': metadata,
        }
    
    def _extract_audio(self, video_path: Path) -> Path:
        """
        Extract audio from video file using FFmpeg.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Path to extracted audio file
        """
        audio_path = get_output_path(
            video_path,
            suffix='_audio',
            extension='.wav',
            output_folder=self.config.audio_folder
        )
        
        # Skip if already exists and not overwriting
        if audio_path.exists() and not self.config.overwrite:
            logger.debug(f"Audio already exists: {audio_path.name}")
            return audio_path
        
        # Extract audio using FFmpeg
        try:
            stream = ffmpeg.input(str(video_path))
            stream = ffmpeg.output(
                stream,
                str(audio_path),
                acodec=self.config.audio_config.codec,
                ar=self.config.audio_config.sample_rate,
                ac=self.config.audio_config.channels,
                loglevel='error'
            )
            ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            
        except ffmpeg.Error as e:
            error_msg = e.stderr.decode() if e.stderr else str(e)
            raise RuntimeError(f"FFmpeg error: {error_msg}")
        
        return audio_path
    
    def _get_video_metadata(self, video_path: Path) -> Dict:
        """
        Get basic video metadata using FFprobe.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dictionary with metadata
        """
        try:
            probe = ffmpeg.probe(str(video_path))
            video_stream = next(
                (stream for stream in probe['streams'] if stream['codec_type'] == 'video'),
                None
            )
            
            if video_stream:
                return {
                    'duration': float(probe['format'].get('duration', 0)),
                    'width': int(video_stream.get('width', 0)),
                    'height': int(video_stream.get('height', 0)),
                    'fps': eval(video_stream.get('r_frame_rate', '0/1')),
                    'codec': video_stream.get('codec_name', 'unknown'),
                    'size_bytes': int(probe['format'].get('size', 0)),
                }
            else:
                return {}
                
        except Exception as e:
            logger.warning(f"Failed to get metadata for {video_path.name}: {e}")
            return {}
    
    def _save_summary(self):
        """Save processing summary to JSON file."""
        summary_path = self.config.metadata_folder / "step1_summary.json"
        
        summary = {
            'step': 1,
            'description': 'Ingestion and Data Processing',
            'input_folder': str(self.config.input_folder),
            'output_folder': str(self.config.output_folder),
            'audio_folder': str(self.config.audio_folder),
            'transcription_folder': str(self.config.transcription_folder),
            'metadata_folder': str(self.config.metadata_folder),
            'script_path': str(self.config.script_path) if self.config.script_path else None,
            'total_videos': len(self.results),
            'results': self.results,
        }
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, default=str)
        
        logger.info(f"\nSummary saved to: {summary_path}")
