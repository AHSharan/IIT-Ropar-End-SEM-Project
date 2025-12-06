"""Step 2: Audio Transcription using Whisper."""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional
import whisper
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from config import Config
from utils import get_output_path

logger = logging.getLogger("semantic_montage")


class Step2Transcription:
    """
    Step 2: Audio Transcription
    
    - Iterate through all .wav files
    - Create .json for each file with word timestamps
    - Create empty placeholder for visual tagging (to be filled in Step 3)
    """
    
    def __init__(self):
        self.config = Config.get()
        self.model: Optional[whisper.Whisper] = None
        self.audio_files: List[Path] = []
        self.results: Dict[str, Dict] = {}
    
    def run(self, step1_results: Optional[Dict] = None) -> Dict[str, Dict]:
        """
        Execute Step 2 pipeline.
        
        Args:
            step1_results: Optional results from Step 1
            
        Returns:
            Dictionary mapping file_id to transcription results
        """
        logger.info("=" * 60)
        logger.info("STEP 2: AUDIO TRANSCRIPTION")
        logger.info("=" * 60)
        
        # 1. Load Whisper model
        self._load_whisper_model()
        
        # 2. Find audio files
        self._find_audio_files(step1_results)
        
        # 3. Transcribe each audio file
        self._transcribe_audio_files(step1_results)
        
        # 4. Save results summary
        self._save_summary()
        
        logger.info(f"\n✓ Step 2 complete! Transcribed {len(self.results)} audio files")
        return self.results
    
    def _load_whisper_model(self):
        """Load Whisper model."""
        logger.info(f"\nLoading Whisper model: {self.config.whisper_config.model_size}")
        logger.info(f"Device: {self.config.whisper_config.device}")
        
        try:
            self.model = whisper.load_model(
                self.config.whisper_config.model_size,
                device=self.config.whisper_config.device
            )
            logger.info("✓ Whisper model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            logger.info("Trying CPU fallback...")
            self.config.whisper_config.device = "cpu"
            self.model = whisper.load_model(
                self.config.whisper_config.model_size,
                device="cpu"
            )
            logger.info("✓ Whisper model loaded on CPU")
    
    def _find_audio_files(self, step1_results: Optional[Dict]):
        """Find all audio files to transcribe."""
        if step1_results:
            # Use audio files from Step 1 results
            for file_id, result in step1_results.items():
                audio_path = Path(result['audio_path'])
                if audio_path.exists():
                    self.audio_files.append(audio_path)
        else:
            # Search for .wav files in audio folder
            self.audio_files = list(self.config.audio_folder.glob("*_audio.wav"))
        
        logger.info(f"\nFound {len(self.audio_files)} audio file(s) to transcribe")
        
        if not self.audio_files:
            raise ValueError(f"No audio files found in {self.config.audio_folder}")
    
    def _transcribe_audio_files(self, step1_results: Optional[Dict]):
        """Transcribe all audio files."""
        logger.info("\nTranscribing audio files...")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
        ) as progress:
            
            task = progress.add_task(
                "[cyan]Transcribing...",
                total=len(self.audio_files)
            )
            
            for audio_path in self.audio_files:
                progress.update(task, description=f"[cyan]Transcribing {audio_path.name}...")
                
                try:
                    # Get file_id from step1_results if available
                    file_id = self._get_file_id(audio_path, step1_results)
                    
                    result = self._transcribe_single_audio(audio_path, file_id)
                    self.results[file_id] = result
                    
                    logger.info(f"✓ {audio_path.name} -> {len(result['segments'])} segments")
                    
                except Exception as e:
                    logger.error(f"✗ Failed to transcribe {audio_path.name}: {e}")
                
                progress.update(task, advance=1)
    
    def _get_file_id(self, audio_path: Path, step1_results: Optional[Dict]) -> str:
        """Get file_id for an audio file."""
        if step1_results:
            for file_id, result in step1_results.items():
                if Path(result['audio_path']) == audio_path:
                    return file_id
        
        # Generate a simple ID from filename
        return audio_path.stem.replace('_audio', '')
    
    def _transcribe_single_audio(self, audio_path: Path, file_id: str) -> Dict:
        """
        Transcribe a single audio file.
        
        Args:
            audio_path: Path to audio file
            file_id: Unique file identifier
            
        Returns:
            Dictionary with transcription results
        """
        # Output JSON path to transcriptions folder
        json_path = get_output_path(
            audio_path,
            suffix='_transcription',
            extension='.json',
            output_folder=self.config.transcription_folder
        )
        
        # Skip if already exists and not overwriting
        if json_path.exists() and not self.config.overwrite:
            logger.debug(f"Transcription already exists: {json_path.name}")
            with open(json_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        # Transcribe using Whisper
        result = self.model.transcribe(
            str(audio_path),
            language=self.config.whisper_config.language,
            task=self.config.whisper_config.task,
            word_timestamps=self.config.whisper_config.word_timestamps,
            verbose=False
        )
        
        # Format result
        formatted_result = self._format_transcription(result, audio_path, file_id)
        
        # Save to JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(formatted_result, f, indent=2, ensure_ascii=False)
        
        return formatted_result
    
    def _format_transcription(self, whisper_result: Dict, audio_path: Path, file_id: str) -> Dict:
        """
        Format Whisper transcription result.
        
        Args:
            whisper_result: Raw Whisper output
            audio_path: Path to audio file
            file_id: Unique file identifier
            
        Returns:
            Formatted transcription dictionary
        """
        segments = []
        
        for segment in whisper_result.get('segments', []):
            segment_data = {
                'id': segment['id'],
                'start': segment['start'],
                'end': segment['end'],
                'text': segment['text'].strip(),
            }
            
            # Add word-level timestamps if available
            if 'words' in segment:
                segment_data['words'] = [
                    {
                        'word': word['word'].strip(),
                        'start': word['start'],
                        'end': word['end'],
                    }
                    for word in segment['words']
                ]
            
            segments.append(segment_data)
        
        return {
            'file_id': file_id,
            'audio_path': str(audio_path.absolute()),
            'language': whisper_result.get('language', 'unknown'),
            'duration': whisper_result.get('duration', 0),
            'text': whisper_result.get('text', '').strip(),
            'segments': segments,
            'visual_tags': {},  # Placeholder for Step 3
        }
    
    def _save_summary(self):
        """Save processing summary to JSON file."""
        summary_path = self.config.metadata_folder / "step2_summary.json"
        
        summary = {
            'step': 2,
            'description': 'Audio Transcription',
            'output_folder': str(self.config.output_folder),
            'audio_folder': str(self.config.audio_folder),
            'transcription_folder': str(self.config.transcription_folder),
            'metadata_folder': str(self.config.metadata_folder),
            'whisper_model': self.config.whisper_config.model_size,
            'total_transcriptions': len(self.results),
            'results': self.results,
        }
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, default=str, ensure_ascii=False)
        
        logger.info(f"\nSummary saved to: {summary_path}")
