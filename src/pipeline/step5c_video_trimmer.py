"""
Step 5c: Video Trimmer - Trim videos to relevant content only

Analyzes compressed metadata to determine optimal trim points for each video clip
and updates the XML with proper start/duration values.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
import xml.etree.ElementTree as ET

from config import PipelineConfig

logger = logging.getLogger(__name__)


class Step5cVideoTrimmer:
    """Trim videos based on speech and visual analysis."""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.output_folder = config.output_folder / "xml"
        self.compressed_folder = config.output_folder / "compressed_metadata"
    
    def process(self) -> Dict[str, Any]:
        """Process XML and add trim points based on content analysis."""
        logger.info("=" * 60)
        logger.info("STEP 5C: VIDEO TRIMMING")
        logger.info("=" * 60)
        
        # Read existing XML
        xml_file = self.output_folder / "project.fcpxml"
        if not xml_file.exists():
            logger.error("XML file not found. Run Step 5b first.")
            return {'success': False, 'error': 'XML file not found'}
        
        # Parse XML
        tree = ET.parse(xml_file)
        root = tree.getroot()
        
        # Load compressed metadata for all videos
        compressed_lookup = self._load_compressed_metadata()
        
        # Find all asset-clip elements and update their trim points
        clips_updated = 0
        for clip in root.iter('asset-clip'):
            video_id = clip.get('name')
            if not video_id or video_id not in compressed_lookup:
                continue
            
            compressed = compressed_lookup[video_id]
            
            # Calculate optimal trim points
            trim_start, trim_duration = self._calculate_trim_points(compressed)
            
            # Get current values
            current_start = clip.get('start', '0s')
            current_duration = clip.get('duration', '0s')
            current_start_val = float(current_start.replace('s', ''))
            current_duration_val = float(current_duration.replace('s', ''))
            
            # Update if trim points are different (allow 0.5s tolerance)
            if abs(trim_start - current_start_val) > 0.5 or abs(trim_duration - current_duration_val) > 0.5:
                clip.set('start', f"{trim_start}s")
                clip.set('duration', f"{trim_duration}s")
                clips_updated += 1
                logger.info(f"Trimmed {video_id}: {current_start_val:.1f}s/{current_duration_val:.1f}s → {trim_start:.1f}s/{trim_duration:.1f}s")
        
        # Save updated XML
        tree.write(xml_file, encoding='utf-8', xml_declaration=True)
        
        logger.info(f"✓ Updated {clips_updated} clips in XML")
        
        return {
            'success': True,
            'trimmed_count': clips_updated,
            'xml_file': str(xml_file)
        }
    
    def _load_compressed_metadata(self) -> Dict[str, Dict[str, Any]]:
        """Load all compressed metadata files."""
        lookup = {}
        
        for compressed_file in self.compressed_folder.glob("*_compressed.json"):
            video_id = compressed_file.stem.replace('_compressed', '')
            with open(compressed_file, 'r', encoding='utf-8') as f:
                lookup[video_id] = json.load(f)
        
        return lookup
    
    def _calculate_trim_points(self, compressed: Dict[str, Any]) -> tuple:
        """
        Calculate optimal trim start and duration based on content.
        
        Returns:
            (trim_start_seconds, trim_duration_seconds)
        """
        # Get duration from metadata
        metadata = compressed.get('metadata', {})
        duration = metadata.get('duration', 0)
        
        # Strategy 1: Use speech timeline to find content boundaries
        speech_timeline = compressed.get('speech_timeline', [])
        if speech_timeline:
            # Find first and last speech segments
            first_speech = min(seg.get('start', 0) for seg in speech_timeline)
            last_speech = max(seg.get('end', duration) for seg in speech_timeline)
            
            # Add small padding (0.5s before, 1s after)
            trim_start = max(0, first_speech - 0.5)
            trim_end = min(duration, last_speech + 1.0)
            trim_duration = trim_end - trim_start
            
            # If speech covers most of the video, use full duration
            if trim_duration > duration * 0.85:
                return (0, duration)
            
            return (trim_start, trim_duration)
        
        # Strategy 2: Check for visual activity patterns
        timeline = compressed.get('timeline', [])
        if timeline and len(timeline) > 2:
            # Skip first and last segments if they're likely intro/outro
            activity_start = timeline[1].get('start_time', 0)
            activity_end = timeline[-2].get('end_time', duration)
            
            trim_start = max(0, activity_start - 0.5)
            trim_duration = activity_end - trim_start + 1.0
            
            if trim_duration < duration * 0.9 and trim_duration > 2.0:
                return (trim_start, min(trim_duration, duration))
        
        # Default: Use full video if no clear trim points
        return (0, duration)
