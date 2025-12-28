"""
Step 5b: XML Generator - Converts EDL to DaVinci Resolve XML.

Takes Edit Decision List from Step 5a and final_metadata from Step 4,
generates frame-accurate FCPXML for import into DaVinci Resolve.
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
        
        self.console.print(f"[cyan]Loaded EDL with {len(edl['sequence'])} clips[/cyan]")
        
        # Load metadata for each video
        video_metadata = self._load_video_metadata(edl['sequence'])
        
        # Generate FCPXML
        xml_content = self._generate_fcpxml(edl, video_metadata)
        
        # Save XML
        output_file = self.output_folder / f"{edl.get('project_title', 'project').replace(' ', '_')}.fcpxml"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(xml_content)
        
        self.console.print(f"[green]✓[/green] XML generated: {output_file.name}")
        self.console.print(f"  Format: FCPXML (DaVinci Resolve compatible)")
        self.console.print(f"  Clips: {len(edl['sequence'])}")
        self.console.print(f"  Duration: {edl.get('estimated_duration_seconds', 0)}s")
        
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
        """Generate FCPXML content."""
        # FCPXML root
        fcpxml = ET.Element('fcpxml', version="1.9")
        
        # Resources (all video files)
        resources = ET.SubElement(fcpxml, 'resources')
        self._add_resources(resources, edl['sequence'], video_metadata)
        
        # Library
        library = ET.SubElement(fcpxml, 'library')
        event = ET.SubElement(library, 'event', name=edl.get('project_title', 'Untitled'))
        
        # Project
        project = ET.SubElement(event, 'project', name=edl.get('project_title', 'Untitled'))
        
        # Get total duration
        total_duration_seconds = edl.get('estimated_duration_seconds', 0)
        
        # Sequence (timeline)
        sequence = ET.SubElement(project, 'sequence', {
            'format': 'r1',
            'duration': f"{total_duration_seconds}s",
            'tcStart': '0s',
            'tcFormat': 'NDF'
        })
        
        # Spine (main timeline track)
        spine = ET.SubElement(sequence, 'spine')
        
        # Add clips to spine
        self._add_clips_to_spine(spine, edl['sequence'], video_metadata)
        
        # Build XML string with proper declaration and DOCTYPE
        xml_str = ET.tostring(fcpxml, encoding='unicode')
        dom = minidom.parseString(xml_str)
        pretty_xml = dom.toprettyxml(indent="    ")
        
        # Remove the auto-generated XML declaration and add our custom one
        lines = pretty_xml.split('\n')
        lines = [l for l in lines if l.strip() and not l.strip().startswith('<?xml')]
        
        # Add proper header
        header = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n\n'
        return header + '\n'.join(lines)
    
    def _add_resources(self, resources: ET.Element, sequence: List[Dict[str, Any]], video_metadata: Dict[str, Dict[str, Any]]):
        """Add video resources to FCPXML."""
        # Format resource (1080p30)
        ET.SubElement(resources, 'format', {
            'id': 'r1',
            'name': 'FFVideoFormat1080p30',
            'frameDuration': '1001/30000s',
            'width': '1920',
            'height': '1080'
        })
        
        # Asset resources for each video
        for clip in sequence:
            video_id = clip['video_id']
            metadata = video_metadata.get(video_id, {})
            
            # Get actual source file from metadata (absolute path)
            source_file = metadata.get('source_file', '')
            if not source_file:
                # Fallback: construct path from config
                source_file = str(self.config.input_folder / f"{video_id}.mp4")
            
            # Convert to file:// URL (Windows paths need forward slashes)
            source_url = source_file.replace('\\', '/')
            if not source_url.startswith('file://'):
                source_url = f"file:///{source_url}"
            
            fps = metadata.get('fps', 30)
            duration = metadata.get('duration', 0)
            
            # CRITICAL: Get actual duration from video file if metadata is 0
            if duration == 0:
                try:
                    import cv2
                    video_path = self.config.input_folder / f"{video_id}.mp4"
                    if video_path.exists():
                        cap = cv2.VideoCapture(str(video_path))
                        fps = cap.get(cv2.CAP_PROP_FPS)
                        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                        duration = frame_count / fps if fps > 0 else 10
                        cap.release()
                        logger.info(f"Read duration from video file {video_id}: {duration}s")
                    else:
                        duration = 10
                        logger.warning(f"Video file not found for {video_id}, using default 10s")
                except Exception as e:
                    duration = 10
                    logger.warning(f"Failed to read duration for {video_id}: {e}")
            
            ET.SubElement(resources, 'asset', {
                'id': f"asset_{video_id}",
                'name': video_id,
                'src': source_url,
                'start': '0s',
                'duration': f"{int(duration)}s",
                'hasVideo': '1',
                'hasAudio': '1',
                'format': 'r1'
            })
    
    def _add_clips_to_spine(self, spine: ET.Element, sequence: List[Dict[str, Any]], video_metadata: Dict[str, Dict[str, Any]]):
        """Add clips to the spine (timeline) using EDL timing.
        V1 clips play sequentially in spine, V2 clips are nested inside V1 as children."""
        
        # Separate V1 and V2 clips
        v1_clips = [c for c in sequence if c.get('track') == 'V1']
        v2_clips = [c for c in sequence if c.get('track') == 'V2']
        
        # Sort V1 clips by start time
        v1_clips.sort(key=lambda x: x.get('start_time_seconds', 0))
        
        # Build V1 timeline with nested V2 overlays
        for v1_clip in v1_clips:
            v1_id = v1_clip['video_id']
            v1_metadata = video_metadata.get(v1_id, {})
            v1_start = v1_clip.get('start_time_seconds', 0)
            
            # Get V1 duration
            v1_duration = v1_metadata.get('duration', 0)
            if v1_duration == 0:
                try:
                    import cv2
                    video_path = self.config.input_folder / f"{v1_id}.mp4"
                    if video_path.exists():
                        cap = cv2.VideoCapture(str(video_path))
                        fps = cap.get(cv2.CAP_PROP_FPS)
                        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                        v1_duration = frame_count / fps if fps > 0 else 10
                        cap.release()
                    else:
                        v1_duration = 10
                except:
                    v1_duration = 10
            
            v1_end = v1_start + v1_duration
            
            # Create V1 asset-clip
            v1_attrs = {
                'name': v1_id,
                'ref': f"asset_{v1_id}",
                'offset': f"{int(v1_start)}s",
                'start': '0s',
                'duration': f"{int(v1_duration)}s"
            }
            v1_element = ET.SubElement(spine, 'asset-clip', v1_attrs)
            
            # Find V2 clips that overlap with this V1 clip
            for v2_clip in v2_clips:
                v2_start = v2_clip.get('start_time_seconds', 0)
                
                # Check if V2 starts during this V1 clip
                if v1_start <= v2_start < v1_end:
                    v2_id = v2_clip['video_id']
                    v2_metadata = video_metadata.get(v2_id, {})
                    
                    # Get V2 duration
                    v2_duration = v2_metadata.get('duration', 0)
                    if v2_duration == 0:
                        try:
                            import cv2
                            video_path = self.config.input_folder / f"{v2_id}.mp4"
                            if video_path.exists():
                                cap = cv2.VideoCapture(str(video_path))
                                fps = cap.get(cv2.CAP_PROP_FPS)
                                frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                                v2_duration = frame_count / fps if fps > 0 else 5
                                cap.release()
                            else:
                                v2_duration = 5
                        except:
                            v2_duration = 5
                    
                    # Calculate relative offset within V1 clip
                    relative_offset = v2_start - v1_start
                    
                    # Nest V2 inside V1 as child
                    v2_attrs = {
                        'name': v2_id,
                        'ref': f"asset_{v2_id}",
                        'lane': '1',
                        'offset': f"{int(relative_offset)}s",
                        'start': '0s',
                        'duration': f"{int(v2_duration)}s"
                    }
                    ET.SubElement(v1_element, 'asset-clip', v2_attrs)
