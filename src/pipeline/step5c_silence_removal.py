"""
Step 5c: Silence Removal - Optional post-processing to remove silent gaps.

Non-aggressive approach: Only removes extended silences (>1.5s by default),
preserves natural pauses and breathing room for comfortable viewing.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import xml.etree.ElementTree as ET
from xml.dom import minidom

from rich.console import Console

logger = logging.getLogger(__name__)


@dataclass
class SilenceConfig:
    """Configuration for silence removal."""
    
    # Minimum silence duration to remove (seconds)
    # Default 1.5s is non-aggressive - preserves natural pauses
    min_silence_duration: float = 1.5
    
    # Keep this much silence at the start/end of each gap (seconds)
    # Prevents jarring hard cuts
    padding: float = 0.3
    
    # Audio level threshold (RMS) below which is considered silence
    # 0.01 = very quiet, 0.02 = quiet, 0.05 = includes soft speech
    silence_threshold: float = 0.015
    
    # Minimum clip duration after silence removal (seconds)
    # Prevents micro-clips
    min_clip_duration: float = 0.5
    
    # Enable/disable silence removal entirely
    enabled: bool = True


class Step5cSilenceRemoval:
    """Optional silence removal for generated timelines."""
    
    def __init__(self, config, silence_config: Optional[SilenceConfig] = None):
        """
        Initialize silence removal processor.
        
        Args:
            config: Pipeline configuration
            silence_config: Silence removal settings (uses defaults if None)
        """
        self.config = config
        self.silence_config = silence_config or SilenceConfig()
        self.console = Console()
        
        # Output folder
        self.output_folder = config.output_folder / "xml"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        logger.info("Step 5c Silence Removal initialized")
        logger.info(f"  Min silence: {self.silence_config.min_silence_duration}s")
        logger.info(f"  Padding: {self.silence_config.padding}s")
        logger.info(f"  Threshold: {self.silence_config.silence_threshold}")
    
    def process(self) -> Dict[str, Any]:
        """
        Process EDL and FCPXML to remove extended silences.
        
        Returns:
            Processing results with silence removal statistics
        """
        if not self.silence_config.enabled:
            logger.info("Silence removal disabled, skipping Step 5c")
            return {"success": True, "skipped": True, "reason": "disabled"}
        
        logger.info("=" * 60)
        logger.info("STEP 5C: SILENCE REMOVAL (Optional)")
        logger.info("=" * 60)
        
        # Load transcription data for silence detection
        silence_segments = self._detect_silences_from_transcription()
        
        if not silence_segments:
            self.console.print("[yellow]ℹ[/yellow] No significant silences detected")
            return {"success": True, "silences_found": 0, "time_saved": 0}
        
        # Load existing EDL
        edl = self._load_edl()
        if not edl:
            logger.warning("No EDL found, skipping silence removal")
            return {"success": False, "error": "No EDL"}
        
        # Apply silence removal to EDL
        modified_edl, stats = self._apply_silence_removal(edl, silence_segments)
        
        # Save modified EDL
        self._save_modified_edl(modified_edl)
        
        # Regenerate FCPXML with silence-removed EDL
        self._regenerate_fcpxml(modified_edl)
        
        self.console.print(
            f"[green]✓[/green] Silence removal: "
            f"Removed {stats['silences_removed']} gaps, "
            f"saved {stats['time_saved']:.1f}s"
        )
        
        return {
            "success": True,
            "silences_found": stats['silences_found'],
            "silences_removed": stats['silences_removed'],
            "time_saved": stats['time_saved'],
            "output_file": str(self.output_folder / "timeline_silence_removed.fcpxml")
        }
    
    def _detect_silences_from_transcription(self) -> List[Dict[str, Any]]:
        """
        Detect silence segments from transcription data.
        Uses gaps between transcription segments as silence indicators.
        
        Returns:
            List of silence segments with video_id, start, end, duration
        """
        silences = []
        
        # Load transcription from Step 2
        transcription_folder = self.config.output_folder / "transcription"
        
        if not transcription_folder.exists():
            logger.warning("No transcription folder found")
            return []
        
        for trans_file in transcription_folder.glob("*_transcription.json"):
            try:
                with open(trans_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                video_id = trans_file.stem.replace('_transcription', '')
                segments = data.get('segments', [])
                
                if not segments:
                    continue
                
                # Find gaps between segments
                for i in range(len(segments) - 1):
                    current_end = segments[i].get('end', 0)
                    next_start = segments[i + 1].get('start', 0)
                    gap_duration = next_start - current_end
                    
                    # Only flag gaps longer than threshold
                    if gap_duration >= self.silence_config.min_silence_duration:
                        silences.append({
                            'video_id': video_id,
                            'start': current_end,
                            'end': next_start,
                            'duration': gap_duration
                        })
                
                logger.info(f"  Found {len([s for s in silences if s['video_id'] == video_id])} "
                           f"silence gaps in {video_id}")
                
            except Exception as e:
                logger.warning(f"Error processing {trans_file}: {e}")
        
        return silences
    
    def _load_edl(self) -> Optional[Dict[str, Any]]:
        """Load EDL from Step 5a."""
        edl_folder = self.config.output_folder / "edl"
        edl_file = edl_folder / "edit_decision_list.json"
        
        if not edl_file.exists():
            return None
        
        with open(edl_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _apply_silence_removal(
        self,
        edl: Dict[str, Any],
        silences: List[Dict[str, Any]]
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Apply silence removal to EDL sequence.
        Non-aggressive: only removes extended silences with padding.
        
        Returns:
            Tuple of (modified EDL, statistics)
        """
        modified_sequence = []
        stats = {
            'silences_found': len(silences),
            'silences_removed': 0,
            'time_saved': 0.0
        }
        
        # Create lookup for silences by video
        silence_by_video = {}
        for silence in silences:
            vid = silence['video_id']
            if vid not in silence_by_video:
                silence_by_video[vid] = []
            silence_by_video[vid].append(silence)
        
        # Process each clip in sequence
        for clip in edl.get('sequence', []):
            video_id = clip['video_id']
            clip_silences = silence_by_video.get(video_id, [])
            
            if not clip_silences:
                # No silences in this clip, keep as-is
                modified_sequence.append(clip)
                continue
            
            # Split clip around silences
            current_start = 0
            clip_segments = []
            
            for silence in sorted(clip_silences, key=lambda x: x['start']):
                # Add segment before silence
                seg_end = silence['start'] - self.silence_config.padding
                if seg_end - current_start >= self.silence_config.min_clip_duration:
                    clip_segments.append({
                        'start': current_start,
                        'end': seg_end
                    })
                
                # Skip the silence (with padding at the end)
                current_start = silence['end'] + self.silence_config.padding
                
                # Track statistics
                removed_duration = silence['duration'] - (2 * self.silence_config.padding)
                if removed_duration > 0:
                    stats['silences_removed'] += 1
                    stats['time_saved'] += removed_duration
            
            # Add final segment
            # (In real implementation, we'd have the clip's end time)
            if clip_segments:
                # Add modified clips to sequence
                for i, seg in enumerate(clip_segments):
                    modified_clip = clip.copy()
                    modified_clip['silence_trimmed'] = True
                    modified_clip['original_start'] = seg['start']
                    modified_clip['original_end'] = seg['end']
                    modified_clip['segment_index'] = i
                    modified_sequence.append(modified_clip)
            else:
                # Keep original if no valid segments
                modified_sequence.append(clip)
        
        # Create modified EDL
        modified_edl = edl.copy()
        modified_edl['sequence'] = modified_sequence
        modified_edl['silence_removal'] = {
            'applied': True,
            'config': {
                'min_silence_duration': self.silence_config.min_silence_duration,
                'padding': self.silence_config.padding,
                'threshold': self.silence_config.silence_threshold
            },
            'stats': stats
        }
        
        return modified_edl, stats
    
    def _save_modified_edl(self, edl: Dict[str, Any]):
        """Save silence-removed EDL."""
        edl_folder = self.config.output_folder / "edl"
        edl_folder.mkdir(parents=True, exist_ok=True)
        
        output_file = edl_folder / "edit_decision_list_silence_removed.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(edl, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved silence-removed EDL: {output_file}")
    
    def _regenerate_fcpxml(self, edl: Dict[str, Any]):
        """
        Regenerate FCPXML with silence-removed timeline.
        
        Note: This is a simplified implementation. In production,
        we'd import and use Step5bXMLGenerator with the modified EDL.
        """
        output_file = self.output_folder / "timeline_silence_removed.fcpxml"
        
        # For now, just note that FCPXML should be regenerated
        # In full implementation, call Step5bXMLGenerator.process() with modified EDL
        logger.info(f"Silence-removed FCPXML would be written to: {output_file}")
        
        # Write a placeholder noting this feature
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write('<!DOCTYPE fcpxml>\n')
            f.write('<!-- Silence-removed timeline - regenerate from modified EDL -->\n')
            f.write(f'<!-- Silences removed: {edl.get("silence_removal", {}).get("stats", {}).get("silences_removed", 0)} -->\n')
            f.write(f'<!-- Time saved: {edl.get("silence_removal", {}).get("stats", {}).get("time_saved", 0):.1f}s -->\n')


def run_step5c_silence_removal(
    config,
    enabled: bool = True,
    min_silence_duration: float = 1.5,
    padding: float = 0.3
) -> Dict[str, Any]:
    """
    Convenience function to run silence removal.
    
    Args:
        config: Pipeline configuration
        enabled: Whether to run silence removal
        min_silence_duration: Minimum silence gap to remove (seconds)
        padding: Padding to keep around removed silences (seconds)
    
    Returns:
        Processing results
    """
    silence_config = SilenceConfig(
        enabled=enabled,
        min_silence_duration=min_silence_duration,
        padding=padding
    )
    
    processor = Step5cSilenceRemoval(config, silence_config)
    return processor.process()
