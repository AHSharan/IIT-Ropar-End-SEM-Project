"""
Step 4b: Timeline Compression for LLM Token Efficiency

Takes Step 4 merged files and compresses them by:
1. Aggregating consecutive similar frames into segments (fuzzy logic)
2. Compressing verbose descriptions into structured data
3. Keeping full spoken sentences (removing individual words)
4. Moving constant technical data to top-level metadata
5. Removing redundant fields (lighting, edge_density, resolution per frame)

Target: 80-85% size reduction (53KB → 8-10KB)
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

from config import Config

logger = logging.getLogger(__name__)


class Step4bCompressor:
    """Compresses Step 4 merged timelines for efficient LLM processing"""
    
    def __init__(self, config: Config):
        self.config = config
        
    def process(self, merged_file: Path, output_dir: Path) -> Path:
        """
        Compress a Step 4 merged file
        
        Args:
            merged_file: Path to Step 4 merged JSON
            output_dir: Directory for compressed output
            
        Returns:
            Path to compressed JSON file
        """
        logger.info(f"Compressing: {merged_file.name}")
        
        # Load full timeline
        with open(merged_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Extract constant metadata (resolution, edge_density stats)
        global_metadata = self._extract_global_metadata(data)
        
        # Compress timeline by aggregating similar frames
        compressed_timeline = self._aggregate_frames_to_segments(data['timeline'])
        
        # Create speech-only timeline (separate from visual segments)
        speech_timeline = self._create_speech_timeline(data['full_transcription'])
        
        # Build compressed structure
        compressed = {
            "video_id": data['video_id'],
            "video_path": data['video_path'],
            "metadata": {
                **data['metadata'],
                **global_metadata
            },
            "language": data['language'],
            "speech_timeline": speech_timeline,
            "timeline": compressed_timeline,  # Keep for compatibility with digest/sequencer
            "visual_segments": compressed_timeline,  # Alias for clarity
            "duration_seconds": data['metadata'].get('duration', 0),  # Add for digest creator
            "fps": data['metadata'].get('fps', 0),  # Add for digest creator
            "width": data['metadata'].get('width', 0),  # Add for digest creator
            "height": data['metadata'].get('height', 0),  # Add for digest creator
            "summary": {
                "original_keyframes": data['summary']['total_keyframes'],
                "compressed_segments": len(compressed_timeline),
                "compression_ratio": f"{(1 - len(compressed_timeline) / data['summary']['total_keyframes']) * 100:.1f}%",
                "total_speech_segments": len(speech_timeline)
            },
            "source_file": str(merged_file),
            "processing": {
                "step": "4b",
                "status": "compressed_for_llm",
                "note": "Compressed timeline using fuzzy segmentation logic"
            }
        }
        
        # Save compressed file
        output_file = output_dir / merged_file.name.replace('_merged.json', '_compressed.json')
        output_dir.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(compressed, f, indent=2)
        
        # Calculate actual compression
        original_size = merged_file.stat().st_size
        compressed_size = output_file.stat().st_size
        reduction = (1 - compressed_size / original_size) * 100
        
        logger.info(f"✓ Compressed: {original_size / 1024:.1f}KB → {compressed_size / 1024:.1f}KB ({reduction:.1f}% reduction)")
        
        return output_file
    
    def _extract_global_metadata(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract constant technical data from all frames"""
        timeline = data['timeline']
        
        # Get resolution (constant across all frames)
        resolution = None
        for frame in timeline:
            if 'technical' in frame.get('visual', {}) and 'resolution' in frame['visual']['technical']:
                resolution = frame['visual']['technical']['resolution']
                break
        
        # Calculate average edge density (if available)
        edge_densities = []
        for frame in timeline:
            tech = frame.get('visual', {}).get('technical', {})
            if 'edge_density' in tech:
                edge_densities.append(tech['edge_density'])
        
        avg_edge_density = sum(edge_densities) / len(edge_densities) if edge_densities else None
        
        return {
            "resolution": resolution,
            "avg_edge_density": round(avg_edge_density, 4) if avg_edge_density else None
        }
    
    def _is_unknown_frame(self, frame: Dict) -> bool:
        """
        Hybrid strategy to detect unknown/failed analysis frames
        
        Primary indicators (any = unknown):
        - Description contains "Analysis unavailable"
        - Description contains "No scene description"
        - shot_type == "unknown"
        
        Secondary indicators (3+ = unknown):
        - location_type == "unknown"
        - indoor_outdoor == "unknown"
        - lighting == "unknown"
        - angle == "unknown"
        - movement == "unknown"
        """
        # Primary: Check description
        description = frame.get('description', '')
        if 'Analysis unavailable' in description:
            return True
        
        visual = frame.get('visual', {})
        scene = visual.get('scene', {})
        
        if 'No scene description' in scene.get('description', ''):
            return True
        
        # Primary: Check shot_type
        if visual.get('camera', {}).get('shot_type') == 'unknown':
            return True
        
        if frame.get('shot_type') == 'unknown':
            return True
        
        # Secondary: Count unknown fields
        unknown_count = 0
        if scene.get('location_type') == 'unknown':
            unknown_count += 1
        if scene.get('indoor_outdoor') == 'unknown':
            unknown_count += 1
        if scene.get('lighting') == 'unknown':
            unknown_count += 1
        if visual.get('camera', {}).get('angle') == 'unknown':
            unknown_count += 1
        if visual.get('camera', {}).get('movement') == 'unknown':
            unknown_count += 1
        
        # If 3+ secondary fields are unknown, it's likely a failed frame
        return unknown_count >= 3
    
    def _filter_unknown_frames(self, timeline: List[Dict], min_frames: int = 5) -> Tuple[List[Dict], Dict]:
        """
        Filter out unknown frames from timeline
        
        Args:
            timeline: Full timeline with all frames
            min_frames: Minimum frames to keep (even if unknown)
            
        Returns:
            (filtered_timeline, stats_dict)
        """
        total_frames = len(timeline)
        
        # Identify unknown frames
        valid_frames = []
        unknown_frames = []
        
        for frame in timeline:
            if self._is_unknown_frame(frame):
                unknown_frames.append(frame)
            else:
                valid_frames.append(frame)
        
        unknown_count = len(unknown_frames)
        unknown_ratio = unknown_count / total_frames if total_frames > 0 else 0
        
        # Decision logic
        if len(valid_frames) < min_frames:
            # Not enough valid frames, keep everything
            logger.warning(f"Only {len(valid_frames)} valid frames found (< {min_frames}), keeping all frames")
            filtered = timeline
            removed = 0
        elif unknown_ratio > 0.4:
            # High unknown ratio (>40%), remove all unknown frames
            logger.info(f"High unknown ratio ({unknown_ratio*100:.1f}%), removing {unknown_count} unknown frames")
            filtered = valid_frames
            removed = unknown_count
        else:
            # Low unknown ratio, keep all frames for continuity
            logger.info(f"Low unknown ratio ({unknown_ratio*100:.1f}%), keeping all frames")
            filtered = timeline
            removed = 0
        
        stats = {
            'total_frames': total_frames,
            'unknown_frames': unknown_count,
            'unknown_ratio': round(unknown_ratio * 100, 1),
            'removed_frames': removed,
            'kept_frames': len(filtered)
        }
        
        return filtered, stats
    
    def _aggregate_frames_to_segments(self, timeline: List[Dict]) -> List[Dict]:
        """
        Aggregate consecutive similar frames into segments using fuzzy logic
        
        STEP 1: Filter unknown frames (hybrid strategy)
        STEP 2: Aggregate valid frames into segments
        
        Break points:
        - Shot type change (close-up → medium-shot)
        - Person visibility change (person enters/leaves frame)
        - Speech boundary (silence → speech or vice versa)
        - Mood shift (neutral → happy)
        - Quality change (clear → blurry)
        """
        if not timeline:
            return []
        
        # STEP 1: Filter unknown frames using hybrid strategy
        filtered_timeline, filter_stats = self._filter_unknown_frames(timeline, min_frames=5)
        
        # Log filtering results
        if filter_stats['removed_frames'] > 0:
            logger.info(f"  Filtered: {filter_stats['removed_frames']} unknown frames removed ({filter_stats['unknown_ratio']}% were unknown)")
        
        # Use filtered timeline for aggregation
        timeline = filtered_timeline
        
        segments = []
        current_segment = {
            "start_time": timeline[0]['timestamp'],
            "end_time": timeline[0]['timestamp'],
            "frames": [timeline[0]]
        }
        
        for i in range(1, len(timeline)):
            prev_frame = timeline[i-1]
            curr_frame = timeline[i]
            
            should_break, reason = self._should_break_segment(prev_frame, curr_frame)
            
            if should_break:
                # Finalize current segment
                segments.append(self._finalize_segment(current_segment, reason))
                
                # Start new segment
                current_segment = {
                    "start_time": curr_frame['timestamp'],
                    "end_time": curr_frame['timestamp'],
                    "frames": [curr_frame]
                }
            else:
                # Extend current segment
                current_segment['end_time'] = curr_frame['timestamp']
                current_segment['frames'].append(curr_frame)
        
        # Finalize last segment
        segments.append(self._finalize_segment(current_segment, "end_of_video"))
        
        return segments
    
    def _should_break_segment(self, frame1: Dict, frame2: Dict) -> Tuple[bool, Optional[str]]:
        """
        Determine if new segment should start using fuzzy logic
        
        Returns:
            (should_break, reason)
        """
        vis1 = frame1.get('visual', {})
        vis2 = frame2.get('visual', {})
        
        # Break on shot type change
        shot1 = vis1.get('camera', {}).get('shot_type')
        shot2 = vis2.get('camera', {}).get('shot_type')
        if shot1 and shot2 and shot1 != shot2:
            return True, "shot_change"
        
        # Break when person enters/leaves
        person_vis1 = vis1.get('people', {}).get('visible', False)
        person_vis2 = vis2.get('people', {}).get('visible', False)
        if person_vis1 != person_vis2:
            return True, "person_visibility_change"
        
        # Break on speech boundaries
        has_speech1 = frame1.get('has_speech', False)
        has_speech2 = frame2.get('has_speech', False)
        if has_speech1 != has_speech2:
            return True, "speech_boundary"
        
        # Break on mood shift
        mood1 = vis1.get('mood')
        mood2 = vis2.get('mood')
        if mood1 and mood2 and mood1 != mood2:
            # Exception: neutral → happy/happy → neutral is minor, don't break
            if not (set([mood1, mood2]) == {'neutral', 'happy'}):
                return True, "mood_change"
        
        # Break on quality issues (blurry flag change)
        blur1 = vis1.get('technical', {}).get('is_blurry', False)
        blur2 = vis2.get('technical', {}).get('is_blurry', False)
        if blur1 != blur2:
            return True, "quality_change"
        
        return False, None
    
    def _finalize_segment(self, segment: Dict, break_reason: str) -> Dict:
        """
        Convert frame group into compressed segment
        
        Compression techniques:
        - Aggregate descriptions (first frame description + note about consistency)
        - Average technical values
        - Remove redundant fields (lighting, resolution, edge_density per frame)
        - Keep structured data only
        """
        frames = segment['frames']
        first_frame = frames[0]
        last_frame = frames[-1]
        
        # Get representative visual data (from first clear frame)
        visual = None
        for frame in frames:
            vis = frame.get('visual', {})
            if not vis.get('technical', {}).get('is_blurry', False):
                visual = vis
                break
        if not visual:
            visual = first_frame.get('visual', {})
        
        # Aggregate description (compressed format)
        description = self._compress_description(visual.get('description', ''), len(frames))
        
        # Average brightness across segment
        brightnesses = [f.get('visual', {}).get('technical', {}).get('brightness', 0) for f in frames]
        avg_brightness = sum(brightnesses) / len(brightnesses) if brightnesses else 0
        
        # Get speech info (full sentence only, no individual words)
        has_speech = any(f.get('has_speech', False) for f in frames)
        dialogue = None
        if has_speech:
            # Get full spoken text from any frame with speech
            for frame in frames:
                if frame.get('has_speech') and frame.get('dialogue'):
                    dialogue = frame['dialogue']
                    break
        
        return {
            "start_time": segment['start_time'],
            "end_time": segment['end_time'],
            "duration": round(segment['end_time'] - segment['start_time'], 2),
            "frame_count": len(frames),
            "description": description,
            "has_speech": has_speech,
            "dialogue": dialogue,
            "people": {
                "visible": visual.get('people', {}).get('visible', False),
                "count": visual.get('people', {}).get('count', 0),
                "actions": visual.get('people', {}).get('actions', []),
                "expressions": visual.get('people', {}).get('expressions', [])
            },
            "scene": {
                "location_type": visual.get('scene', {}).get('location_type'),
                "indoor_outdoor": visual.get('scene', {}).get('indoor_outdoor')
            },
            "camera": {
                "shot_type": visual.get('camera', {}).get('shot_type'),
                "angle": visual.get('camera', {}).get('angle'),
                "movement": visual.get('camera', {}).get('movement')
            },
            "mood": visual.get('mood'),
            "technical": {
                "avg_brightness": round(avg_brightness, 2),
                "has_blurry_frames": any(f.get('visual', {}).get('technical', {}).get('is_blurry', False) for f in frames)
            },
            "break_reason": break_reason
        }
    
    def _compress_description(self, description: str, frame_count: int) -> str:
        """
        Compress verbose description into concise format
        
        Strategy: Keep first sentence + add note about frame count
        """
        if not description:
            return ""
        
        # Get first sentence
        first_sentence = description.split('.')[0] + '.'
        
        # Add frame count note if multiple frames
        if frame_count > 1:
            return f"{first_sentence} (Consistent across {frame_count} frames)"
        else:
            return first_sentence
    
    def _create_speech_timeline(self, full_transcription: Dict) -> List[Dict]:
        """
        Create separate speech timeline with full sentences only
        
        Removes individual words, keeps only segment-level data
        """
        segments = full_transcription.get('segments', [])
        
        speech_timeline = []
        for seg in segments:
            speech_timeline.append({
                "start": seg['start'],
                "end": seg['end'],
                "text": seg['text'],
                "duration": round(seg['end'] - seg['start'], 2)
            })
        
        return speech_timeline
    
    def process_batch(self, input_dir: Path, output_dir: Path) -> Dict[str, Any]:
        """
        Process all Step 4 merged files in a directory
        
        Args:
            input_dir: Directory containing *_merged.json files
            output_dir: Directory for compressed output
            
        Returns:
            Processing statistics
        """
        merged_files = list(input_dir.glob("*_merged.json"))
        
        if not merged_files:
            logger.warning(f"No *_merged.json files found in {input_dir}")
            return {"processed": 0, "failed": 0}
        
        logger.info(f"Found {len(merged_files)} files to compress")
        
        processed = 0
        failed = 0
        total_original_size = 0
        total_compressed_size = 0
        
        for merged_file in merged_files:
            try:
                original_size = merged_file.stat().st_size
                output_file = self.process(merged_file, output_dir)
                compressed_size = output_file.stat().st_size
                
                total_original_size += original_size
                total_compressed_size += compressed_size
                processed += 1
                
            except Exception as e:
                logger.error(f"Failed to compress {merged_file.name}: {e}")
                failed += 1
        
        # Calculate overall statistics
        overall_reduction = (1 - total_compressed_size / total_original_size) * 100 if total_original_size > 0 else 0
        
        stats = {
            "processed": processed,
            "failed": failed,
            "total_original_size_kb": round(total_original_size / 1024, 2),
            "total_compressed_size_kb": round(total_compressed_size / 1024, 2),
            "overall_reduction_percent": round(overall_reduction, 1),
            "avg_original_size_kb": round(total_original_size / 1024 / processed, 2) if processed > 0 else 0,
            "avg_compressed_size_kb": round(total_compressed_size / 1024 / processed, 2) if processed > 0 else 0
        }
        
        logger.info(f"\n{'='*60}")
        logger.info(f"COMPRESSION SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Files processed: {processed}/{len(merged_files)}")
        logger.info(f"Total size: {stats['total_original_size_kb']}KB → {stats['total_compressed_size_kb']}KB")
        logger.info(f"Overall reduction: {stats['overall_reduction_percent']}%")
        logger.info(f"Average file: {stats['avg_original_size_kb']}KB → {stats['avg_compressed_size_kb']}KB")
        
        return stats
