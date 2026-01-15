"""Step 4: Audio-Visual Merger - Combines transcription and visual tags into unified timeline."""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from config import Config

logger = logging.getLogger(__name__)


class Step4Merger:
    """Merges audio transcriptions and visual tags into a unified timeline."""
    
    def __init__(self, config):
        """Initialize the merger with configuration."""
        self.config = config
        self.transcription_folder = config.transcription_folder
        self.visual_tags_folder = config.visual_tags_folder
        self.output_folder = config.final_metadata_folder
        self.step1_metadata = self._load_step1_metadata()
        
        logger.info("Step 4: Audio-Visual Merger initialized")
    
    def _load_step1_metadata(self) -> Dict[str, Any]:
        """Load Step 1 metadata summary for video metadata lookup."""
        step1_summary_path = self.config.metadata_folder / "step1_summary.json"
        if step1_summary_path.exists():
            logger.info(f"Loading Step 1 metadata from {step1_summary_path}")
            with open(step1_summary_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            logger.warning("Step 1 metadata not found - video metadata will be incomplete")
            return {}
    
    def process(self, video_files: List[Path]) -> Dict[str, Any]:
        """
        Process all videos to merge audio and visual data.
        
        Args:
            video_files: List of video file paths to process
            
        Returns:
            Dictionary with processing results
        """
        results = {
            "total_videos": len(video_files),
            "merged_successfully": 0,
            "failed": 0,
            "merged_files": []
        }
        
        logger.info(f"Merging audio-visual data for {len(video_files)} videos...")
        
        for idx, video_path in enumerate(video_files, 1):
            video_id = video_path.stem
            logger.info(f"[{idx}/{len(video_files)}] Processing {video_id}...")
            
            try:
                merged_data = self._merge_single_video(video_id, video_path)
                
                if merged_data:
                    # Save merged timeline (FULL VERSION - no data loss)
                    output_file = self.output_folder / f"{video_id}_merged.json"
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(merged_data, f, indent=2, ensure_ascii=False)
                    
                    results["merged_successfully"] += 1
                    results["merged_files"].append(str(output_file))
                    
                    # Calculate file size
                    file_size_kb = output_file.stat().st_size / 1024
                    logger.info(f"✓ Merged data saved to {output_file.name} ({file_size_kb:.1f} KB)")
                else:
                    results["failed"] += 1
                    logger.warning(f"✗ Failed to merge {video_id} - missing input files")
                    
            except Exception as e:
                results["failed"] += 1
                logger.error(f"✗ Error merging {video_id}: {e}", exc_info=True)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Step 4 Complete: {results['merged_successfully']}/{results['total_videos']} videos merged")
        logger.info(f"{'='*60}\n")
        
        return results
    
    def _merge_single_video(self, video_id: str, video_path: Path) -> Optional[Dict[str, Any]]:
        """
        Merge audio and visual data for a single video.
        
        Args:
            video_id: Video identifier
            video_path: Path to original video file
            
        Returns:
            Merged timeline dictionary or None if inputs missing
        """
        # Load transcription
        transcription_file = self.transcription_folder / f"{video_id}_audio_transcription.json"
        if not transcription_file.exists():
            logger.warning(f"Transcription file not found: {transcription_file}")
            return None
        
        with open(transcription_file, 'r', encoding='utf-8') as f:
            transcription_data = json.load(f)
        
        # Load visual tags
        visual_tags_file = self.visual_tags_folder / f"{video_id}.json"
        if not visual_tags_file.exists():
            logger.warning(f"Visual tags file not found: {visual_tags_file}")
            return None
        
        with open(visual_tags_file, 'r', encoding='utf-8') as f:
            visual_data = json.load(f)
        
        # Create unified timeline
        merged_timeline = self._create_unified_timeline(
            transcription_data, 
            visual_data, 
            video_id, 
            video_path
        )
        
        return merged_timeline
    
    def _create_unified_timeline(
        self, 
        transcription_data: Dict[str, Any], 
        visual_data: Dict[str, Any],
        video_id: str,
        video_path: Path
    ) -> Dict[str, Any]:
        """
        Create a unified timeline using VISUAL KEYFRAMES as the primary backbone.
        Speech is overlaid on the visual timeline where it exists.
        
        Logic:
        1. Visual keyframes define the timeline structure (what's happening)
        2. Speech segments are matched to overlapping keyframes
        3. If no speech at a keyframe → marked as "[no speech]"
        
        Args:
            transcription_data: Audio transcription with word timestamps
            visual_data: Visual tags with keyframe timestamps
            video_id: Video identifier
            video_path: Path to original video
            
        Returns:
            Unified timeline dictionary
        """
        # Extract segments from transcription
        segments = transcription_data.get("segments", [])
        
        # Extract visual timeline (PRIMARY DRIVER)
        visual_timeline = visual_data.get("timeline", [])
        
        if not visual_timeline:
            logger.warning(f"No visual keyframes found for {video_id}")
            return self._create_empty_timeline(video_id, video_path, transcription_data)
        
        # Create timeline entries - ONE PER KEYFRAME
        timeline = []
        
        # Process each VISUAL KEYFRAME (primary loop)
        for keyframe in visual_timeline:
            timestamp = keyframe.get("timestamp", 0.0)
            
            # Find overlapping speech segment(s) at this timestamp
            matching_speech = self._find_speech_at_timestamp(segments, timestamp)
            
            # Extract keyframe visual data
            entry = {
                "timestamp": round(timestamp, 2),
                
                # SPEECH: May be present or absent
                "dialogue": matching_speech.get("text", None) if matching_speech else None,
                "has_speech": matching_speech is not None,
                
                # Word-level timing (for trim points if speech exists)
                "speech_timing": {
                    "segment_start": matching_speech.get("start") if matching_speech else None,
                    "segment_end": matching_speech.get("end") if matching_speech else None,
                    "first_word_start": self._get_first_word_time(matching_speech),
                    "last_word_end": self._get_last_word_time(matching_speech)
                } if matching_speech else None,
                
                # VISUAL: Rich Qwen2-VL analysis
                "visual": {
                    "description": keyframe.get("description", ""),
                    "objects": keyframe.get("objects", []),
                    "people": keyframe.get("people", {}),
                    "scene": keyframe.get("scene", {}),
                    "camera": keyframe.get("camera", {}),
                    "mood": keyframe.get("mood", ""),
                    "activity": keyframe.get("activity", ""),
                    "shot_type": keyframe.get("shot_type", "unknown"),
                    "frame_type": keyframe.get("frame_type", "unknown"),
                    "technical": keyframe.get("technical", {})
                },
                
                # LLM ANALYSIS PLACEHOLDERS (Step 5 fills these)
                "analysis": {
                    "roll_type": None,  # "a-roll" (talking head) or "b-roll" (visuals/cutaway)
                    "importance_score": None,  # 0.0-1.0
                    "keep_in_edit": None,  # true/false
                    "edit_quality": [],  # ["good_take", "filler_words", "umm_ahh", etc.]
                    "suggested_action": None  # "keep", "trim", "remove"
                }
            }
            
            timeline.append(entry)
        
        # Calculate statistics
        total_keyframes = len(timeline)
        keyframes_with_speech = sum(1 for entry in timeline if entry["has_speech"])
        keyframes_without_speech = total_keyframes - keyframes_with_speech
        
        # Get video metadata from Step 1 (proper source of truth)
        step1_meta = self._get_video_metadata_from_step1(video_path)
        
        # Use Step 1 metadata if available, otherwise fall back to visual_data
        video_metadata = {
            "duration": step1_meta.get("duration", visual_data.get("duration", 0.0)),
            "width": step1_meta.get("width", visual_data.get("width", 0)),
            "height": step1_meta.get("height", visual_data.get("height", 0)),
            "fps": step1_meta.get("fps", visual_data.get("fps", 0)),
            "codec": step1_meta.get("codec", visual_data.get("codec", "unknown")),
            "bitrate": step1_meta.get("bitrate", visual_data.get("bitrate", 0))
        }
        
        video_duration = video_metadata["duration"]
        
        # Create final structure
        merged_data = {
            "video_id": video_id,
            "video_path": str(video_path.absolute()),
            
            # PRESERVE ALL METADATA - No data loss
            "metadata": video_metadata,
            "language": transcription_data.get("language", "unknown"),
            
            # TIMELINE: Visual keyframes with optional speech overlay
            "timeline": timeline,
            
            # STATISTICS
            "summary": {
                "total_keyframes": total_keyframes,
                "keyframes_with_speech": keyframes_with_speech,
                "keyframes_without_speech": keyframes_without_speech,
                "speech_coverage": round(keyframes_with_speech / total_keyframes * 100, 1) if total_keyframes > 0 else 0,
                "avg_keyframe_gap": round(video_duration / total_keyframes, 2) if total_keyframes > 0 else 0,
                "video_duration": round(video_duration, 2),
                "total_speech_segments": len(segments)
            },
            
            # PRESERVE FULL WORD-LEVEL DATA - No loss
            "full_transcription": {
                "segments": segments,  # Complete word timestamps preserved
                "language": transcription_data.get("language", "unknown"),
                "note": "Complete word-level timing data for precise editing"
            },
            
            # REFERENCE TO SOURCE FILES
            "source_files": {
                "full_transcription": f"transcriptions/{video_id}_audio_transcription.json",
                "full_visual_tags": f"visual_tags/{video_id}.json"
            },
            
            "processing": {
                "step": 4,
                "status": "visual_primary_timeline",
                "note": "Timeline driven by visual keyframes, speech overlaid where present. ALL data preserved - no loss.",
                "ready_for_llm_analysis": True,
                "next_step": "Step 4b will create compressed version for token efficiency"
            }
        }
        
        return merged_data
    
    def _find_speech_at_timestamp(self, segments: List[Dict], timestamp: float) -> Optional[Dict]:
        """
        Find speech segment that overlaps with a given timestamp.
        
        Args:
            segments: List of transcription segments
            timestamp: Time in seconds
            
        Returns:
            Matching segment dict or None
        """
        for segment in segments:
            start = segment.get("start", 0.0)
            end = segment.get("end", 0.0)
            
            # Check if timestamp falls within this segment
            if start <= timestamp <= end:
                return segment
        
        return None
    
    def _get_first_word_time(self, segment: Optional[Dict]) -> Optional[float]:
        """Get timestamp of first word in segment."""
        if not segment:
            return None
        
        words = segment.get("words", [])
        if words:
            return words[0].get("start")
        
        return segment.get("start")
    
    def _get_last_word_time(self, segment: Optional[Dict]) -> Optional[float]:
        """Get timestamp of last word in segment."""
        if not segment:
            return None
        
        words = segment.get("words", [])
        if words:
            return words[-1].get("end")
        
        return segment.get("end")
    
    def _get_video_metadata_from_step1(self, video_path: Path) -> Dict[str, Any]:
        """
        Get video metadata from Step 1 summary by matching video path.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Metadata dict with duration, width, height, fps, codec, bitrate
        """
        if not self.step1_metadata:
            return {}
        
        # Step 1 stores videos by hash in 'results' dict
        results = self.step1_metadata.get('results', {})
        
        # Find matching video by comparing video_path
        video_path_str = str(video_path.absolute())
        for file_hash, video_info in results.items():
            if video_info.get('video_path') == video_path_str:
                metadata = video_info.get('metadata', {})
                logger.debug(f"Found Step 1 metadata for {video_path.name}: {metadata.get('duration')}s, {metadata.get('width')}x{metadata.get('height')}, {metadata.get('fps')}fps")
                return metadata
        
        # Fallback: try matching by video name
        for file_hash, video_info in results.items():
            if video_info.get('video_name') == video_path.name:
                metadata = video_info.get('metadata', {})
                logger.debug(f"Found Step 1 metadata by name for {video_path.name}")
                return metadata
        
        logger.warning(f"No Step 1 metadata found for {video_path.name}")
        return {}
    
    def _create_empty_timeline(
        self, 
        video_id: str, 
        video_path: Path, 
        transcription_data: Dict
    ) -> Dict[str, Any]:
        """Create timeline when no visual keyframes available (fallback)."""
        logger.warning(f"Creating audio-only timeline for {video_id}")
        
        segments = transcription_data.get("segments", [])
        timeline = [{"timestamp": seg.get("start", 0), "text": seg.get("text", "")} for seg in segments]
        
        return {
            "video_id": video_id,
            "video_path": str(video_path.absolute()),
            
            # PRESERVE METADATA
            "metadata": {
                "duration": round(transcription_data.get("duration", 0.0), 2),
                "note": "No visual keyframes available - audio-only timeline"
            },
            "language": transcription_data.get("language", "unknown"),
            
            "timeline": timeline,
            
            "summary": {
                "total_keyframes": len(timeline),
                "keyframes_with_speech": len(timeline),
                "keyframes_without_speech": 0,
                "speech_coverage": 100.0,
                "video_duration": round(transcription_data.get("duration", 0.0), 2),
                "total_speech_segments": len(segments)
            },
            
            # PRESERVE FULL WORD-LEVEL DATA
            "full_transcription": {
                "segments": segments,
                "language": transcription_data.get("language", "unknown"),
                "note": "Complete word-level timing data preserved"
            },
            
            "processing": {
                "step": 4,
                "status": "audio_only_timeline",
                "note": "No visual keyframes available - audio segments only. ALL data preserved."
            }
        }
    
    def _aggregate_visual_frames(
        self, 
        visual_timeline: List[Dict[str, Any]], 
        start: float, 
        end: float
    ) -> Dict[str, Any]:
        """
        Aggregate multiple Qwen2-VL frame analyses into a compressed summary.
        Combines rich VLM data while reducing token count.
        
        Args:
            visual_timeline: List of Qwen2-VL frame entries
            start: Start time in seconds
            end: End time in seconds
            
        Returns:
            Compressed visual summary dictionary
        """
        # Find frames within time range
        frames = [
            f for f in visual_timeline 
            if start <= f.get("timestamp", 0.0) <= end
        ]
        
        if not frames:
            return {
                "has_person": False,
                "has_face": False,
                "objects": [],
                "scene_type": "unknown",
                "activity": "",
                "dominant_mood": "",
                "quality": {},
                "frame_count": 0
            }
        
        # Aggregate data from Qwen2-VL frames
        from collections import Counter
        
        # Collect objects across frames
        all_objects = []
        all_activities = []
        all_moods = []
        expressions = []
        actions = []
        locations = []
        
        for frame in frames:
            # Objects
            objects = frame.get("objects", [])
            all_objects.extend(objects)
            
            # Activities
            activity = frame.get("activity", "")
            if activity:
                all_activities.append(activity)
            
            # Mood
            mood = frame.get("mood", "")
            if mood:
                all_moods.append(mood)
            
            # People data
            people = frame.get("people", {})
            if people:
                expressions.extend(people.get("expressions", []))
                actions.extend(people.get("actions", []))
            
            # Scene
            scene = frame.get("scene", {})
            if scene:
                location = scene.get("location_type", "")
                if location:
                    locations.append(location)
        
        # Get most common items
        object_counts = Counter(all_objects)
        mood_counts = Counter(all_moods)
        location_counts = Counter(locations)
        expr_counts = Counter(expressions)
        action_counts = Counter(actions)
        
        # Top 5 objects
        primary_objects = [obj for obj, _ in object_counts.most_common(5)]
        
        # Most common mood, location, expression, action
        dominant_mood = mood_counts.most_common(1)[0][0] if mood_counts else ""
        scene_type = location_counts.most_common(1)[0][0] if location_counts else "unknown"
        dominant_expression = expr_counts.most_common(1)[0][0] if expr_counts else None
        dominant_action = action_counts.most_common(1)[0][0] if action_counts else None
        
        # Technical quality metrics (averaged)
        brightness_values = [
            f.get("technical", {}).get("brightness", 0) 
            for f in frames 
            if f.get("technical", {}).get("brightness")
        ]
        
        blur_scores = [
            f.get("technical", {}).get("blur_score", 0) 
            for f in frames 
            if f.get("technical", {}).get("blur_score")
        ]
        
        # Most representative activity (first non-empty)
        representative_activity = next((a for a in all_activities if a), "")
        
        # Compress to summary with Qwen2-VL rich data
        return {
            "has_person": any(f.get("has_person", False) for f in frames),
            "has_face": any(f.get("has_face", False) for f in frames),
            "face_count": max((f.get("technical", {}).get("face_count", 0) for f in frames), default=0),
            
            # Rich visual description from VLM
            "objects": primary_objects,  # Top 5 objects
            "scene_type": scene_type,  # Most common location
            "activity": representative_activity,  # What's happening
            "dominant_mood": dominant_mood,  # Overall emotional tone
            "dominant_expression": dominant_expression,  # Most common facial expression
            "dominant_action": dominant_action,  # Most common physical action
            "shot_type": frames[0].get("shot_type", "unknown") if frames else "unknown",
            
            # Technical quality (averaged)
            "quality": {
                "avg_brightness": round(sum(brightness_values) / len(brightness_values), 1) if brightness_values else 0,
                "is_blurry": any(f.get("technical", {}).get("is_blurry", False) for f in frames),
                "avg_blur_score": round(sum(blur_scores) / len(blur_scores), 1) if blur_scores else 0
            },
            
            "frame_count": len(frames),
            "timestamps": [round(f.get("timestamp", 0.0), 2) for f in frames]  # Preserve timing
        }


def main():
    """Test the merger with sample data."""
    from config import PipelineConfig
    
    # Example configuration
    config = PipelineConfig(
        input_folder=Path("E:/A_Sharan/Videos/I am MOving out/Video clipsss")
    )
    
    merger = Step4Merger(config)
    
    # Find video files
    video_files = [
        f for f in config.input_folder.iterdir()
        if f.suffix.lower() in config.video_extensions
    ]
    
    if video_files:
        results = merger.process(video_files)
        print(f"\nMerged {results['merged_successfully']} videos successfully!")
    else:
        print("No video files found!")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    main()
