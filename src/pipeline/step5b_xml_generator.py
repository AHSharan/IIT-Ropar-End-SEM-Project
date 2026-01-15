"""
Step 5b: XML Generator - Converts EDL to DaVinci Resolve XML.

Takes Edit Decision List from Step 5a and final_metadata from Step 4,
generates frame-accurate FCPXML for import into DaVinci Resolve.

FCPXML 1.9 Format - Compatible with DaVinci Resolve 17+ and Final Cut Pro X
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import timedelta
import xml.etree.ElementTree as ET
from xml.dom import minidom

from rich.console import Console

from config import PipelineConfig

logger = logging.getLogger(__name__)


def frames_to_timecode(frames: int, fps: float = 30) -> str:
    """Convert frame count to FCPXML rational time format."""
    # FCPXML uses rational time: frames/fps as fraction
    # For 30fps: 1 frame = 1001/30000s (for NTSC compatibility)
    return f"{int(frames * 1001)}/{int(fps * 1000)}s"


def seconds_to_fcpxml_time(seconds: float, fps: float = 30) -> str:
    """Convert seconds to FCPXML rational time format."""
    frames = int(seconds * fps)
    return frames_to_timecode(frames, fps)


class Step5bXMLGenerator:
    """Generate DaVinci Resolve XML from EDL."""
    
    def __init__(self, config: PipelineConfig):
        """
        Initialize the XML generator.
        
        Args:
            config: Pipeline configuration
        """
        self.config = config
        self.console = Console()
        
        # Output folder
        self.output_folder = config.output_folder / "xml"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        logger.info("Step 5b XML Generator initialized")
        logger.info(f"  Output: {self.output_folder}")
    
    def process(self) -> Dict[str, Any]:
        """
        Generate DaVinci Resolve XML from EDL.
        
        Returns:
            Processing results
        """
        logger.info("=" * 60)
        logger.info("STEP 5B: XML GENERATION")
        logger.info("=" * 60)
        
        # Load EDL from Step 5a
        edl = self._load_edl()
        
        if not edl or 'sequence' not in edl:
            logger.error("No valid EDL found. Run Step 5a first.")
            return {"success": False, "error": "No EDL"}
        
        # EDL loaded
        
        # Load metadata for each video
        video_metadata = self._load_video_metadata(edl['sequence'])
        
        # Generate FCPXML
        xml_content = self._generate_fcpxml(edl, video_metadata)
        
        # Save XML
        output_file = self.output_folder / f"{edl.get('project_title', 'project').replace(' ', '_')}.fcpxml"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(xml_content)
        
        self.console.print(f"[green]✓[/green] FCPXML exported: {output_file.name} ({len(edl['sequence'])} clips)")
        
        logger.info(f"✓ Step 5b completed: {output_file}")
        
        return {
            "success": True,
            "output_file": str(output_file),
            "clip_count": len(edl['sequence'])
        }
    
    def _load_edl(self) -> Optional[Dict[str, Any]]:
        """Load EDL from Step 5a."""
        edl_folder = self.config.output_folder / "edl"
        edl_file = edl_folder / "edit_decision_list.json"
        
        if not edl_file.exists():
            logger.error(f"EDL not found: {edl_file}")
            return None
        
        with open(edl_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_video_metadata(self, sequence: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Load final_metadata for each video in sequence."""
        metadata_folder = self.config.final_metadata_folder
        video_metadata = {}
        
        for clip in sequence:
            video_id = clip['video_id']
            # Try both naming conventions
            metadata_file = metadata_folder / f"{video_id}_merged.json"
            if not metadata_file.exists():
                metadata_file = metadata_folder / f"{video_id}_final.json"
            
            if metadata_file.exists():
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Extract actual duration from nested metadata structure
                    duration = 10  # fallback
                    if 'metadata' in data and 'duration' in data['metadata']:
                        duration = data['metadata']['duration']
                    elif 'summary' in data and 'video_duration' in data['summary']:
                        duration = data['summary']['video_duration']
                    elif 'duration' in data:
                        duration = data['duration']
                    
                    # Get source file path
                    source_file = data.get('source_file') or data.get('video_path', '')
                    
                    video_metadata[video_id] = {
                        'duration': duration,
                        'fps': data.get('metadata', {}).get('fps', 30),
                        'source_file': source_file
                    }
                    logger.info(f"Loaded metadata for {video_id}: duration={duration}s")
            else:
                logger.warning(f"Metadata not found for {video_id}")
                # Create minimal metadata
                video_metadata[video_id] = {
                    "duration": 10,
                    "fps": 30,
                    "source_file": ""
                }
        
        return video_metadata
    
    def _generate_fcpxml(self, edl: Dict[str, Any], video_metadata: Dict[str, Dict[str, Any]]) -> str:
        """Generate FCPXML content with proper frame-accurate timing."""
        
        fps = 30  # Default fps
        
        # Build XML manually for better control
        xml_lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<!DOCTYPE fcpxml>',
            '',
            '<fcpxml version="1.9">',
            '    <resources>',
            '        <!-- Format: 1080p @ 30fps -->',
            '        <format id="r1" name="FFVideoFormat1080p30" frameDuration="1001/30000s" width="1920" height="1080"/>',
        ]
        
        # Add asset resources
        unique_videos = {}
        for clip in edl['sequence']:
            vid = clip['video_id']
            if vid not in unique_videos:
                meta = video_metadata.get(vid, {})
                duration = meta.get('duration', clip.get('duration_seconds', 10))
                source = meta.get('source_file', '')
                
                if not source:
                    # Try to find the file
                    for ext in ['.mp4', '.mov', '.MP4', '.MOV']:
                        test_path = self.config.input_folder / f"{vid}{ext}"
                        if test_path.exists():
                            source = str(test_path)
                            break
                
                unique_videos[vid] = {'duration': duration, 'source': source, 'fps': meta.get('fps', 30)}
        
        # Add assets
        for vid, meta in unique_videos.items():
            source_url = meta['source'].replace('\\', '/')
            if not source_url.startswith('file://'):
                source_url = f"file:///{source_url}"
            
            dur_frames = int(meta['duration'] * fps)
            dur_time = f"{dur_frames * 1001}/{fps * 1000}s"
            
            xml_lines.append(f'        <asset id="r_{vid}" name="{vid}" uid="{vid}" src="{source_url}" start="0s" duration="{dur_time}" hasVideo="1" hasAudio="1" format="r1" audioSources="1" audioChannels="2"/>')
        
        xml_lines.append('    </resources>')
        xml_lines.append('')
        
        # Library and Project
        project_name = edl.get('project_title', 'Semantic_Montage')
        xml_lines.append('    <library>')
        xml_lines.append(f'        <event name="{project_name}">')
        xml_lines.append(f'            <project name="{project_name}">')
        
        # Calculate total duration
        total_duration = sum(clip.get('duration_seconds', 0) for clip in edl['sequence'])
        total_frames = int(total_duration * fps)
        total_time = f"{total_frames * 1001}/{fps * 1000}s"
        
        xml_lines.append(f'                <sequence format="r1" duration="{total_time}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k">')
        xml_lines.append('                    <spine>')
        
        # Add clips sequentially
        current_offset = 0
        for i, clip in enumerate(edl['sequence']):
            vid = clip['video_id']
            clip_duration = clip.get('duration_seconds', unique_videos.get(vid, {}).get('duration', 10))
            
            # Calculate times in frames
            offset_frames = int(current_offset * fps)
            dur_frames = int(clip_duration * fps)
            
            offset_time = f"{offset_frames * 1001}/{fps * 1000}s"
            dur_time = f"{dur_frames * 1001}/{fps * 1000}s"
            
            # Add clip with proper timing
            scene = clip.get('scene', '')
            xml_lines.append(f'                        <!-- Clip {i+1}: {vid} ({scene}) -->')
            xml_lines.append(f'                        <asset-clip ref="r_{vid}" name="{vid}" offset="{offset_time}" duration="{dur_time}" start="0s" tcFormat="NDF">')
            
            # Add audio configuration
            xml_lines.append('                            <adjust-volume amount="0dB"/>')
            xml_lines.append('                        </asset-clip>')
            
            current_offset += clip_duration
        
        xml_lines.append('                    </spine>')
        xml_lines.append('                </sequence>')
        xml_lines.append('            </project>')
        xml_lines.append('        </event>')
        xml_lines.append('    </library>')
        xml_lines.append('</fcpxml>')
        
        return '\n'.join(xml_lines)
