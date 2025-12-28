"""
Step 4d: Transcript Extractor (Rule-based, No LLM)

Extracts chronological transcript text from final_metadata for Step 5a sequencing.
Simple, fast, no API calls - just text extraction.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any

from config import PipelineConfig

logger = logging.getLogger(__name__)


class Step4dTranscriptExtractor:
    """Rule-based transcript extraction from final_metadata."""
    
    def __init__(self, config: PipelineConfig):
        """
        Initialize the transcript extractor.
        
        Args:
            config: Pipeline configuration
        """
        self.config = config
        
        # Output folder
        self.output_folder = config.output_folder / "transcripts"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Step 4d: Transcript Extractor initialized")
        logger.info(f"  Output: {self.output_folder}")
    
    def process(self) -> Dict[str, Any]:
        """
        Process all videos to extract transcripts.
        
        Returns:
            Summary dictionary with processing results
        """
        logger.info("=" * 60)
        logger.info("STEP 4d: TRANSCRIPT EXTRACTION")
        logger.info("=" * 60)
        
        # Use final_metadata as source
        input_folder = self.config.final_metadata_folder
        file_pattern = "*_merged.json"
        
        if not input_folder.exists():
            raise FileNotFoundError(f"Input folder not found: {input_folder}")
        
        input_files = list(input_folder.glob(file_pattern))
        
        if not input_files:
            raise FileNotFoundError(f"No files found matching {file_pattern} in {input_folder}")
        
        logger.info(f"Found {len(input_files)} files to process")
        logger.info(f"Input: {input_folder}")
        logger.info(f"Output: {self.output_folder}")
        
        results = {
            "total_files": len(input_files),
            "successful": 0,
            "failed": 0,
            "output_files": [],
            "errors": []
        }
        
        for idx, input_file in enumerate(input_files, 1):
            video_id = input_file.stem.replace("_merged", "")
            logger.info(f"[{idx}/{len(input_files)}] Extracting: {video_id}")
            
            try:
                # Load input data
                with open(input_file, 'r', encoding='utf-8') as f:
                    video_data = json.load(f)
                
                # Extract transcript
                transcript_data = self._extract_transcript(video_data, video_id)
                
                # Save output
                output_file = self.output_folder / f"{video_id}_transcript.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(transcript_data, f, indent=2, ensure_ascii=False)
                
                logger.info(f"  ✓ Saved: {output_file.name}")
                
                results["successful"] += 1
                results["output_files"].append(str(output_file))
                    
            except Exception as e:
                logger.error(f"  ✗ Error processing {video_id}: {e}")
                results["failed"] += 1
                results["errors"].append(f"{video_id}: {str(e)}")
        
        logger.info(f"\n{'=' * 60}")
        logger.info(f"Step 4d Complete: {results['successful']}/{results['total_files']} transcripts extracted")
        logger.info(f"{'=' * 60}")
        
        return results
    
    def _extract_transcript(self, video_data: Dict[str, Any], video_id: str) -> Dict[str, Any]:
        """
        Extract chronological transcript text (no word-level timing).
        
        Args:
            video_data: Final metadata from Step 4
            video_id: Video identifier
            
        Returns:
            Simple transcript dictionary
        """
        # Extract from full_transcription
        full_transcription = video_data.get("full_transcription", {})
        segments = full_transcription.get("segments", [])
        language = full_transcription.get("language", "en")
        
        if not segments:
            return {
                "video_id": video_id,
                "source_file": video_data.get("video_path", "unknown"),
                "has_speech": False,
                "language": language,
                "transcript": ""
            }
        
        # Build chronological text (just the text, no timings)
        transcript_text = " ".join(seg.get("text", "").strip() for seg in segments)
        
        # Calculate total speech duration
        total_duration = sum(
            seg.get("end", 0) - seg.get("start", 0) 
            for seg in segments
        )
        
        return {
            "video_id": video_id,
            "source_file": video_data.get("video_path", "unknown"),
            "has_speech": True,
            "language": language,
            "transcript": transcript_text,
            "total_speech_duration": round(total_duration, 2),
            "segment_count": len(segments)
        }
