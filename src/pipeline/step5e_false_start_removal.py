"""
Step 5e: False Start Removal - Detects and removes false starts in A-roll footage.

Analyzes Whisper transcripts for repeated sentence beginnings (false starts),
validates against LLM visual tags to only process A-roll, and updates FCPXML
by removing false start segments and adjusting all subsequent clip offsets.

Non-aggressive: Only removes clear false starts with high confidence.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from difflib import SequenceMatcher
import xml.etree.ElementTree as ET

from rich.console import Console
from rich.table import Table

from config import PipelineConfig

logger = logging.getLogger(__name__)


@dataclass
class FalseStart:
    """Represents a detected false start segment."""
    video_id: str
    segment_index: int
    start_time: float
    end_time: float
    duration: float
    false_text: str
    corrected_text: str
    confidence: float


@dataclass
class FalseStartConfig:
    """Configuration for false start detection."""
    min_similarity: float = 0.6  # 60% word similarity threshold
    min_gap_duration: float = 0.3  # Minimum gap between false start and restart (seconds)
    max_gap_duration: float = 2.0  # Maximum gap to consider related (seconds)
    min_segment_words: int = 2  # Minimum words to analyze
    trigger_words: List[str] = None  # Words indicating false start
    
    def __post_init__(self):
        if self.trigger_words is None:
            self.trigger_words = [
                'because', 'wait', 'uh', 'um', 'er', 'ah',
                'sorry', 'no', 'actually', 'i mean'
            ]


class Step5eFalseStartRemoval:
    """Remove false starts from A-roll footage."""
    
    def __init__(self, config: PipelineConfig):
        """
        Initialize the false start removal step.
        
        Args:
            config: Pipeline configuration
        """
        self.config = config
        self.console = Console()
        self.false_start_config = FalseStartConfig()
        
        # Input paths
        self.transcription_folder = config.output_folder / "transcription"
        self.digest_path = config.output_folder / "compression" / "digest.json"
        self.xml_path = config.output_folder / "xml" / "project_timeline.fcpxml"
        
        # Output paths
        self.output_folder = config.output_folder / "false_starts"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        self.updated_xml_path = config.output_folder / "xml" / "project_timeline.fcpxml"
        
        logger.info("Step 5e False Start Removal initialized")
        logger.info(f"  Config: min_similarity={self.false_start_config.min_similarity}")
        logger.info(f"  Output: {self.output_folder}")
    
    def process(self) -> Dict[str, Any]:
        """
        Detect and remove false starts from A-roll footage.
        
        Returns:
            Processing results with removed segments and updated XML path
        """
        logger.info("=" * 60)
        logger.info("STEP 5e: FALSE START REMOVAL")
        logger.info("=" * 60)
        
        results = {
            'status': 'success',
            'false_starts_detected': [],
            'total_duration_removed': 0.0,
            'videos_processed': 0,
            'xml_updated': False
        }
        
        try:
            # Step 1: Load digest to identify A-roll videos
            if not self.digest_path.exists():
                logger.warning("Digest not found, cannot identify A-roll videos")
                return results
            
            with open(self.digest_path, 'r', encoding='utf-8') as f:
                digest = json.load(f)
            
            # Step 2: Identify A-roll videos from digest
            a_roll_videos = self._identify_a_roll_videos(digest)
            logger.info(f"Identified {len(a_roll_videos)} A-roll videos")
            
            if not a_roll_videos:
                logger.info("No A-roll videos detected, skipping false start removal")
                return results
            
            # Step 3: Process each A-roll video for false starts
            all_false_starts = []
            for video_id in a_roll_videos:
                false_starts = self._detect_false_starts_in_video(video_id)
                if false_starts:
                    all_false_starts.extend(false_starts)
                    results['videos_processed'] += 1
            
            results['false_starts_detected'] = [
                {
                    'video_id': fs.video_id,
                    'start_time': fs.start_time,
                    'end_time': fs.end_time,
                    'duration': fs.duration,
                    'false_text': fs.false_text,
                    'corrected_text': fs.corrected_text,
                    'confidence': fs.confidence
                }
                for fs in all_false_starts
            ]
            results['total_duration_removed'] = sum(fs.duration for fs in all_false_starts)
            
            # Step 4: Display results
            self._display_results(all_false_starts)
            
            # Step 5: Update FCPXML if false starts detected
            if all_false_starts:
                self._update_fcpxml(all_false_starts)
                results['xml_updated'] = True
                logger.info(f"Updated FCPXML: {self.updated_xml_path}")
            
            # Step 6: Save report
            report_path = self.output_folder / "false_starts_report.json"
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            
            logger.info(f"False start removal complete: {len(all_false_starts)} segments removed")
            
        except Exception as e:
            logger.error(f"Error in false start removal: {e}", exc_info=True)
            results['status'] = 'error'
            results['error'] = str(e)
        
        return results
    
    def _identify_a_roll_videos(self, digest: Dict[str, Any]) -> List[str]:
        """
        Identify A-roll videos from digest using visual tags.
        
        Args:
            digest: Compressed digest with visual analysis
            
        Returns:
            List of video IDs classified as A-roll
        """
        a_roll_videos = []
        
        # Check each video's visual tags
        for video_data in digest.get('videos', []):
            video_id = video_data.get('video_id', '')
            visual_tags = video_data.get('visual_summary', '').lower()
            
            # A-roll indicators: direct address, eye contact, talking to camera
            a_roll_keywords = [
                'direct address', 'eye contact', 'looking at camera',
                'talking to camera', 'facing camera', 'speaking directly'
            ]
            
            if any(keyword in visual_tags for keyword in a_roll_keywords):
                a_roll_videos.append(video_id)
                logger.debug(f"Identified A-roll: {video_id}")
        
        return a_roll_videos
    
    def _detect_false_starts_in_video(self, video_id: str) -> List[FalseStart]:
        """
        Detect false starts in a single video's transcript.
        
        Args:
            video_id: Video identifier
            
        Returns:
            List of detected false starts
        """
        # Load transcription
        transcript_path = self.transcription_folder / f"{video_id}_transcript.json"
        if not transcript_path.exists():
            logger.debug(f"No transcript for {video_id}")
            return []
        
        with open(transcript_path, 'r', encoding='utf-8') as f:
            transcript_data = json.load(f)
        
        segments = transcript_data.get('segments', [])
        if len(segments) < 2:
            return []
        
        false_starts = []
        
        # Compare consecutive segments for false starts
        for i in range(len(segments) - 1):
            seg1 = segments[i]
            seg2 = segments[i + 1]
            
            # Check gap duration between segments
            gap = seg2['start'] - seg1['end']
            if gap < self.false_start_config.min_gap_duration or gap > self.false_start_config.max_gap_duration:
                continue
            
            # Extract and compare word sequences
            words1 = seg1['text'].strip().lower().split()
            words2 = seg2['text'].strip().lower().split()
            
            if len(words1) < self.false_start_config.min_segment_words:
                continue
            if len(words2) < self.false_start_config.min_segment_words:
                continue
            
            # Compare first N words (up to 5)
            compare_length = min(5, len(words1), len(words2))
            words1_start = words1[:compare_length]
            words2_start = words2[:compare_length]
            
            # Calculate similarity
            similarity = SequenceMatcher(None, words1_start, words2_start).ratio()
            
            # Check for trigger words in seg1
            has_trigger = any(trigger in words1 for trigger in self.false_start_config.trigger_words)
            
            # Detect false start
            if similarity >= self.false_start_config.min_similarity or (has_trigger and similarity >= 0.4):
                confidence = similarity if not has_trigger else similarity + 0.2
                confidence = min(confidence, 1.0)
                
                false_start = FalseStart(
                    video_id=video_id,
                    segment_index=i,
                    start_time=seg1['start'],
                    end_time=seg1['end'],
                    duration=seg1['end'] - seg1['start'],
                    false_text=seg1['text'].strip(),
                    corrected_text=seg2['text'].strip(),
                    confidence=confidence
                )
                
                false_starts.append(false_start)
                logger.debug(f"False start detected in {video_id}: '{false_start.false_text}' -> '{false_start.corrected_text}'")
        
        return false_starts
    
    def _update_fcpxml(self, false_starts: List[FalseStart]):
        """
        Update FCPXML by removing false start clips and adjusting offsets.
        
        Args:
            false_starts: List of false starts to remove
        """
        if not self.xml_path.exists():
            logger.warning("FCPXML not found, cannot update")
            return
        
        # Parse XML
        tree = ET.parse(self.xml_path)
        root = tree.getroot()
        
        # Find spine (timeline)
        spine = root.find('.//spine')
        if spine is None:
            logger.warning("No spine found in FCPXML")
            return
        
        # Group false starts by video
        false_starts_by_video = {}
        for fs in false_starts:
            if fs.video_id not in false_starts_by_video:
                false_starts_by_video[fs.video_id] = []
            false_starts_by_video[fs.video_id].append(fs)
        
        # Process clips in spine
        clips_to_remove = []
        offset_adjustments = {}  # Track cumulative offset adjustments
        cumulative_removed = 0.0
        
        for clip in spine.findall('asset-clip'):
            clip_name = clip.get('name', '')
            clip_offset = self._parse_time(clip.get('offset', '0s'))
            clip_duration = self._parse_time(clip.get('duration', '0s'))
            clip_start = self._parse_time(clip.get('start', '0s'))
            
            # Check if this clip contains false starts
            if clip_name in false_starts_by_video:
                for fs in false_starts_by_video[clip_name]:
                    # Check if false start is within this clip
                    if clip_start <= fs.start_time < clip_start + clip_duration:
                        # Mark entire clip for removal if false start covers most of it
                        if fs.duration / clip_duration > 0.7:  # 70% threshold
                            clips_to_remove.append(clip)
                            cumulative_removed += clip_duration
                            logger.debug(f"Marking clip {clip_name} for removal (false start duration: {fs.duration}s)")
                            break
            
            # Apply cumulative offset adjustment to all subsequent clips
            if cumulative_removed > 0:
                new_offset = clip_offset - cumulative_removed
                clip.set('offset', f"{int(new_offset)}s")
        
        # Remove marked clips
        for clip in clips_to_remove:
            spine.remove(clip)
        
        # Write updated XML
        tree.write(self.updated_xml_path, encoding='utf-8', xml_declaration=True)
        logger.info(f"Removed {len(clips_to_remove)} clips, adjusted offsets by -{cumulative_removed:.2f}s")
    
    def _parse_time(self, time_str: str) -> float:
        """Parse time string like '10s' or '10.5s' to float seconds."""
        try:
            return float(time_str.rstrip('s'))
        except:
            return 0.0
    
    def _display_results(self, false_starts: List[FalseStart]):
        """Display false starts in a formatted table."""
        if not false_starts:
            self.console.print("[yellow]No false starts detected[/yellow]")
            return
        
        table = Table(title="False Starts Detected", show_lines=True)
        table.add_column("Video ID", style="cyan")
        table.add_column("Time", style="magenta")
        table.add_column("Duration", style="yellow")
        table.add_column("False Start", style="red")
        table.add_column("Corrected", style="green")
        table.add_column("Confidence", style="blue")
        
        for fs in false_starts:
            table.add_row(
                fs.video_id,
                f"{fs.start_time:.2f}s - {fs.end_time:.2f}s",
                f"{fs.duration:.2f}s",
                fs.false_text[:50] + "..." if len(fs.false_text) > 50 else fs.false_text,
                fs.corrected_text[:50] + "..." if len(fs.corrected_text) > 50 else fs.corrected_text,
                f"{fs.confidence:.2%}"
            )
        
        self.console.print(table)
        self.console.print(f"\n[bold green]Total removed: {sum(fs.duration for fs in false_starts):.2f}s[/bold green]")


def main():
    """Standalone execution for testing."""
    from config import PipelineConfig
    
    config = PipelineConfig(
        input_folder=Path("E:/Video clipsss"),
        output_folder=Path("E:/Video clipsss/.AiEditor")
    )
    
    processor = Step5eFalseStartRemoval(config)
    results = processor.process()
    
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
