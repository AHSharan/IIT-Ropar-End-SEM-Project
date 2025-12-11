"""Step 2: Audio Transcription using Whisper."""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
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
    - Use language hints from longer clips to improve detection on short clips
    - Create empty placeholder for visual tagging (to be filled in Step 3)
    """
    
    def __init__(self):
        self.config = Config.get()
        self.model: Optional[whisper.Whisper] = None
        self.audio_files: List[Path] = []
        self.results: Dict[str, Dict] = {}
        self.detected_language: Optional[str] = None  # Primary language hint
        self.language_confidence: float = 0.0
    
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
        
        # 3. Detect primary language from longer clips (if auto-detecting)
        if self.config.whisper_config.language is None:
            self._detect_primary_language(step1_results)
        else:
            logger.info(f"Using user-specified language: {self.config.whisper_config.language}")
        
        # 4. Transcribe each audio file
        self._transcribe_audio_files(step1_results)
        
        # 5. Save results summary
        self._save_summary()
        
        # 6. Report multi-language videos
        self._report_multilingual_videos()
        
        # 7. Report language corrections
        self._report_language_corrections()
        
        logger.info(f"\n✓ Step 2 complete! Transcribed {len(self.results)} audio files")
        if self.detected_language:
            logger.info(f"  Primary language detected: {self.detected_language} (confidence: {self.language_confidence:.2f})")
        return self.results
    
    def _report_language_corrections(self):
        """Report language constraint statistics."""
        constrained = []
        outside_pool = []
        
        for file_id, result in self.results.items():
            if result.get('language_constrained_to_pool', False):
                constrained.append(file_id)
            if result.get('language_outside_pool', False):
                original = result.get('language', 'unknown')
                outside_pool.append((file_id, original))
        
        if constrained:
            logger.info(f"\n✓ Language pool constraint applied to {len(constrained)} file(s)")
            logger.info(f"  (Forced to use one of: {', '.join(self.config.whisper_config.language_pool)})")
        
        if outside_pool:
            logger.info(f"\n⚠️  {len(outside_pool)} file(s) detected language outside pool:")
            for file_id, lang in outside_pool[:5]:  # Show first 5
                logger.info(f"  • {file_id[:16]}...: {lang}")
            if len(outside_pool) > 5:
                logger.info(f"  ... and {len(outside_pool) - 5} more")
            logger.info(f"  💡 Consider adding '{outside_pool[0][1]}' to --language-pool if correct")
    
    def _report_multilingual_videos(self):
        """Report videos with multiple languages detected."""
        multilingual = []
        
        for file_id, result in self.results.items():
            if result.get('is_multilingual', False):
                languages = result.get('detected_languages', [])
                multilingual.append((file_id, languages))
        
        if multilingual:
            logger.info(f"\n🌍 Multi-language videos detected: {len(multilingual)}")
            for file_id, languages in multilingual[:5]:  # Show first 5
                logger.info(f"  • {file_id}: {', '.join(languages)}")
            if len(multilingual) > 5:
                logger.info(f"  ... and {len(multilingual) - 5} more")
    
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
    
    def _detect_primary_language(self, step1_results: Optional[Dict]):
        """
        Detect primary language from longer audio clips (>10 seconds).
        Uses language_pool to constrain detection to commonly used languages.
        
        Args:
            step1_results: Optional results from Step 1 with duration metadata
        """
        language_pool = self.config.whisper_config.language_pool
        logger.info(f"\n🔍 Detecting primary language from language pool: {', '.join(language_pool)}")
        
        # Find clips longer than 10 seconds
        long_clips = []
        for audio_path in self.audio_files:
            # Get duration from step1_results if available
            duration = 0
            if step1_results:
                file_id = self._get_file_id(audio_path, step1_results)
                if file_id in step1_results:
                    # Duration is nested in metadata
                    metadata = step1_results[file_id].get('metadata', {})
                    duration = metadata.get('duration', 0)
            
            if duration >= 10:  # Only use clips >= 10 seconds
                long_clips.append((audio_path, duration))
        
        if not long_clips:
            logger.info("⚠️  No clips longer than 10s found - will use language pool for all clips")
            # Set most common language as hint (first in pool)
            self.detected_language = language_pool[0] if language_pool else None
            self.language_confidence = 0.5  # Medium confidence
            return
        
        # Sort by duration (longest first) and analyze top 3-5 clips
        long_clips.sort(key=lambda x: x[1], reverse=True)
        clips_to_analyze = min(5, len(long_clips))
        
        logger.info(f"✓ Found {len(long_clips)} clip(s) longer than 10s")
        logger.info(f"Analyzing {clips_to_analyze} longest clip(s) for language hints...")
        
        language_votes: Dict[str, float] = {}
        
        for audio_path, duration in long_clips[:clips_to_analyze]:
            try:
                # Use Whisper's detect_language function (faster than full transcription)
                audio = whisper.load_audio(str(audio_path))
                audio = whisper.pad_or_trim(audio)
                
                # Make log-Mel spectrogram
                if self.model is None:
                    raise RuntimeError("Whisper model not loaded")
                    
                mel = whisper.log_mel_spectrogram(audio).to(self.model.device)
                
                # Detect language - get probabilities for all languages
                _, probs = self.model.detect_language(mel)
                
                # Filter to only languages in our pool
                pool_probs = {lang: probs.get(lang, 0.0) for lang in language_pool}
                
                if pool_probs:
                    detected_lang = max(pool_probs, key=pool_probs.get)  # type: ignore
                    confidence = pool_probs[detected_lang]
                    
                    # Weight by confidence
                    language_votes[detected_lang] = language_votes.get(detected_lang, 0.0) + confidence
                    
                    logger.debug(f"  {audio_path.name} ({duration:.1f}s): {detected_lang} ({confidence:.2f})")
                
            except Exception as e:
                logger.debug(f"  ✗ Failed to detect language for {audio_path.name}: {e}")
        
        if language_votes:
            # Get most common language from pool
            self.detected_language = max(language_votes, key=language_votes.get)  # type: ignore
            self.language_confidence = language_votes[self.detected_language] / clips_to_analyze
            
            logger.info(f"✓ Primary language detected: {self.detected_language} (confidence: {self.language_confidence:.2f})")
            logger.info(f"  This will be used as a hint for shorter clips")
        else:
            logger.info("⚠️  Could not detect primary language - will use language pool for all clips")
            self.detected_language = language_pool[0] if language_pool else None
            self.language_confidence = 0.5
    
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
        
        # Determine language strategy
        # Since Whisper doesn't support language pool constraints, we force the detected language
        # This prevents false positives (Spanish, Nynorsk, Turkish, etc.) for English/Hindi/Telugu audio
        # Priority: user-specified > detected from pool > first language in pool
        
        if self.config.whisper_config.language:
            # User explicitly specified language - use it
            language_to_use = self.config.whisper_config.language
        elif self.detected_language:
            # Use detected primary language from pool (even with low confidence)
            # This prevents Whisper from detecting random languages outside the pool
            language_to_use = self.detected_language
        else:
            # Fallback to first language in pool (usually English)
            language_pool = self.config.whisper_config.language_pool
            language_to_use = language_pool[0] if language_pool else None
        
        # Transcribe using Whisper
        if self.model is None:
            raise RuntimeError("Whisper model not loaded")
            
        result = self.model.transcribe(
            str(audio_path),
            language=language_to_use,
            task=self.config.whisper_config.task,
            word_timestamps=self.config.whisper_config.word_timestamps,
            verbose=False
        )
        
        # Format result
        formatted_result = self._format_transcription(result, audio_path, file_id, language_to_use)
        
        # Validate and correct language if needed
        self._validate_language_pool(formatted_result)
        
        # Save to JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(formatted_result, f, indent=2, ensure_ascii=False)
        
        return formatted_result
    
    def _validate_language_pool(self, result: Dict):
        """
        Validate detected language against language pool.
        If detected language is not in pool, mark it as a potential issue.
        
        Args:
            result: Transcription result dictionary (modified in place)
        """
        detected_lang = result.get('language', 'unknown')
        language_pool = self.config.whisper_config.language_pool
        language_hint = result.get('language_hint_used')
        
        # If we forced a language hint, note that detection was constrained
        if language_hint and language_hint in language_pool:
            result['language_constrained_to_pool'] = True
        
        # If detected language is not in pool (shouldn't happen now that we force language)
        # this indicates the transcription used a different strategy
        if detected_lang not in language_pool and detected_lang != 'unknown':
            logger.debug(
                f"Note: Detected language '{detected_lang}' not in pool {language_pool}. "
                f"This may indicate multi-language content or transcription anomaly."
            )
            result['language_outside_pool'] = True
    
    def _format_transcription(self, whisper_result: Dict, audio_path: Path, file_id: str, language_hint: Optional[str] = None) -> Dict:
        """
        Format Whisper transcription result.
        
        Args:
            whisper_result: Raw Whisper output
            audio_path: Path to audio file
            file_id: Unique file identifier
            language_hint: Optional language hint used for transcription
            
        Returns:
            Formatted transcription dictionary
        """
        segments = []
        detected_languages = set()
        
        for segment in whisper_result.get('segments', []):
            segment_data = {
                'id': segment['id'],
                'start': segment['start'],
                'end': segment['end'],
                'text': segment['text'].strip(),
            }
            
            # Track language per segment if available (for multilingual detection)
            if 'language' in segment:
                segment_data['language'] = segment['language']
                detected_languages.add(segment['language'])
            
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
        
        detected_lang = whisper_result.get('language', 'unknown')
        is_multilingual = len(detected_languages) > 1
        
        return {
            'file_id': file_id,
            'audio_path': str(audio_path.absolute()),
            'language': detected_lang,
            'is_multilingual': is_multilingual,
            'detected_languages': sorted(list(detected_languages)) if detected_languages else [detected_lang],
            'language_hint_used': language_hint,
            'duration': whisper_result.get('duration', 0),
            'text': whisper_result.get('text', '').strip(),
            'segments': segments,
            'visual_tags': {},  # Placeholder for Step 3
            'note': 'Visual context in Step 6 will help resolve any language ambiguities'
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
            'visual_tags_folder': str(self.config.visual_tags_folder),
            'final_metadata_folder': str(self.config.final_metadata_folder),
            'whisper_model': self.config.whisper_config.model_size,
            'primary_language_detected': self.detected_language,
            'language_confidence': self.language_confidence,
            'total_transcriptions': len(self.results),
            'results': self.results,
        }
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, default=str, ensure_ascii=False)
        
        logger.info(f"\nSummary saved to: {summary_path}")
