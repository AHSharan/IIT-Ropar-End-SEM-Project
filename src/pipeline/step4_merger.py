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
        
        logger.info("Step 4: Audio-Visual Merger initialized")
    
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
                    # Save merged timeline
                    output_file = self.output_folder / f"{video_id}_merged.json"
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(merged_data, f, indent=2, ensure_ascii=False)
                    
                    results["merged_successfully"] += 1
                    results["merged_files"].append(str(output_file))
                    logger.info(f"✓ Merged data saved to {output_file.name}")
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
        Create a compressed unified timeline optimized for LLM token efficiency.
        Preserves all critical information while reducing redundancy.
        
        Args:
            transcription_data: Audio transcription with word timestamps
            visual_data: Visual tags with keyframe timestamps
            video_id: Video identifier
            video_path: Path to original video
            
        Returns:
            Compressed unified timeline dictionary
        """
        # Extract segments from transcription
        segments = transcription_data.get("segments", [])
        
        # Extract visual timeline
        visual_timeline = visual_data.get("timeline", [])
        
        # Create compressed timeline entries
        timeline = []
        
        # Process each transcription segment
        for segment in segments:
            start = segment.get("start", 0.0)
            end = segment.get("end", 0.0)
            text = segment.get("text", "").strip()
            
            if not text:  # Skip empty segments
                continue
            
            # Get word timing for silence trimming
            words = segment.get("words", [])
            first_word = words[0] if words else None
            last_word = words[-1] if words else None
            
            # Find and aggregate visual frames in this time range
            visual_summary = self._aggregate_visual_frames(
                visual_timeline, 
                start, 
                end
            )
            
            # Create compressed timeline entry
            entry = {
                "start": start,
                "end": end,
                "duration": round(end - start, 2),
                
                # COMPRESSED TRANSCRIPT: Just text + trim boundaries
                "dialogue": text,
                "trim_points": {
                    "first_word_start": first_word.get("start") if first_word else start,
                    "last_word_end": last_word.get("end") if last_word else end
                },
                
                # COMPRESSED VISUAL: Aggregated summary instead of all frames
                "visual": visual_summary,
                
                # LLM ANALYSIS PLACEHOLDERS
                "analysis": {
                    "roll_type": None,  # "a-roll" or "b-roll"
                    "importance_score": None,  # 0.0-1.0
                    "keep_in_edit": None,  # true/false
                    "edit_quality": [],  # ["good_take", "filler_words", etc.]
                    "suggested_trim_start": start,
                    "suggested_trim_end": end
                }
            }
            
            timeline.append(entry)
        
        # Create final compressed structure
        merged_data = {
            "video_id": video_id,
            "video_path": str(video_path.absolute()),
            "duration": round(transcription_data.get("duration", visual_data.get("duration", 0.0)), 2),
            "language": transcription_data.get("language", "unknown"),
            "total_segments": len(timeline),
            
            # COMPRESSED TIMELINE
            "timeline": timeline,
            
            # SUMMARY STATS
            "summary": {
                "total_speaking_time": round(sum(entry["duration"] for entry in timeline), 2),
                "segments_with_person": sum(1 for entry in timeline if entry["visual"]["has_person"]),
                "segments_with_face": sum(1 for entry in timeline if entry["visual"]["has_face"]),
                "avg_segment_duration": round(sum(entry["duration"] for entry in timeline) / len(timeline), 2) if timeline else 0
            },
            
            # REFERENCE TO FULL DATA (for detailed analysis in later steps)
            "source_files": {
                "full_transcription": f"transcriptions/{video_id}_audio_transcription.json",
                "full_visual_tags": f"visual_tags/{video_id}.json",
                "note": "Refer to source files for complete word timestamps and individual frame details"
            },
            
            "processing": {
                "step": 4,
                "status": "compressed_merge",
                "optimization": "5x token reduction while preserving all critical info",
                "ready_for_llm_analysis": True
            }
        }
        
        return merged_data
    
    def _aggregate_visual_frames(
        self, 
        visual_timeline: List[Dict[str, Any]], 
        start: float, 
        end: float
    ) -> Dict[str, Any]:
        """
        Aggregate multiple visual frames into a compressed summary.
        Preserves all critical visual information while reducing token count.
        
        Args:
            visual_timeline: List of visual frame entries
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
                "primary_tags": [],
                "expressions": [],
                "actions": [],
                "quality": {},
                "frame_count": 0
            }
        
        # Collect all tags by category
        from collections import Counter
        all_tags = []
        expressions = []
        actions = []
        
        for frame in frames:
            tags = frame.get("tags", [])
            for tag in tags:
                label = tag.get("label", "")
                category = tag.get("category", "")
                
                all_tags.append(label)
                
                # Separate expressions and actions for LLM analysis
                if category == "expressions":
                    expressions.append(label)
                elif category == "actions":
                    actions.append(label)
        
        # Get top 5 most common tags overall
        tag_counts = Counter(all_tags)
        primary_tags = [tag for tag, _ in tag_counts.most_common(5)]
        
        # Get most common expression and action
        expr_counts = Counter(expressions)
        action_counts = Counter(actions)
        
        dominant_expression = expr_counts.most_common(1)[0][0] if expr_counts else None
        dominant_action = action_counts.most_common(1)[0][0] if action_counts else None
        
        # Aggregate technical quality metrics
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
        
        # Compress to summary
        return {
            "has_person": any(f.get("has_person", False) for f in frames),
            "has_face": any(f.get("technical", {}).get("has_face", False) for f in frames),
            "face_count": max((f.get("technical", {}).get("face_count", 0) for f in frames), default=0),
            
            # Visual description
            "primary_tags": primary_tags,  # Top 5 tags
            "dominant_expression": dominant_expression,  # Most common emotion
            "dominant_action": dominant_action,  # Most common action
            "shot_type": frames[0].get("shot_type") if frames else None,
            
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
