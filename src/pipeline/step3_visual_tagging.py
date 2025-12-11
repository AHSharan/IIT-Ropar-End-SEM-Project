"""Step 3: Visual Tagging Pipeline - Extract keyframes and analyze with Qwen2-VL."""

import json
import logging
from pathlib import Path
from typing import Dict, Optional
import shutil

from config import Config, PipelineConfig
from utils.keyframe_extractor import KeyframeExtractor
from vision.qwen2vl_analyzer import Qwen2VLAnalyzer

logger = logging.getLogger(__name__)


class Step3VisualTagging:
    """Step 3: Extract keyframes and generate visual tags using Qwen2-VL."""
    
    def __init__(self, config: PipelineConfig):
        """Initialize visual tagging pipeline."""
        self.config = config
        
        # Initialize keyframe extractor
        kf_config = config.keyframe_config
        self.extractor = KeyframeExtractor(
            interval_fps=kf_config.interval_fps,
            scene_threshold=kf_config.scene_threshold,
            min_frame_gap=kf_config.min_frame_gap,
            max_frames=kf_config.max_frames_per_video
        )
        
        # Initialize Qwen2-VL analyzer
        # Force CPU if CUDA not available
        import torch
        device = config.whisper_config.device
        if device == 'cuda' and not torch.cuda.is_available():
            device = 'cpu'
            logger.warning("CUDA not available, using CPU for Qwen2-VL")
        
        self.analyzer = Qwen2VLAnalyzer(
            model_name="Qwen/Qwen2-VL-2B-Instruct",
            device=device
        )
        
        # Temp frames directory
        self.temp_frames_dir = config.output_folder / "temp_frames"
        self.temp_frames_dir.mkdir(exist_ok=True)
        
        # Track processed videos
        self.summary_path = config.metadata_folder / "step3_summary.json"
    
    def process(self, step1_results: Optional[Dict] = None) -> Dict:
        """
        Process all videos for visual tagging.
        
        Args:
            step1_results: Optional results from Step 1 (for metadata)
            
        Returns:
            Summary dict with processing results
        """
        # Load step1 results if not provided
        if step1_results is None:
            step1_summary_path = self.config.metadata_folder / "step1_summary.json"
            if step1_summary_path.exists():
                logger.info(f"Loading Step 1 results from {step1_summary_path}")
                with open(step1_summary_path, 'r', encoding='utf-8') as f:
                    step1_results = json.load(f)
            else:
                logger.warning("No Step 1 results found. Limited metadata available.")
                step1_results = {}
        
        # Get list of videos to process
        video_files = list(self.config.input_folder.glob("*"))
        video_files = [
            f for f in video_files
            if f.suffix.lower() in self.config.video_extensions
        ]
        
        logger.info(f"Found {len(video_files)} video files to process")
        
        # Process each video
        results = {}
        success_count = 0
        error_count = 0
        
        for video_idx, video_path in enumerate(video_files, 1):
            try:
                logger.info(f"\n{'='*60}")
                logger.info(f"Video {video_idx}/{len(video_files)}: {video_path.name}")
                logger.info(f"{'='*60}")
                
                result = self._process_single_video(video_path, step1_results)
                results[video_path.stem] = result
                
                if result.get('status') == 'success':
                    success_count += 1
                else:
                    error_count += 1
                    
            except Exception as e:
                logger.error(f"Error processing {video_path.name}: {e}")
                results[video_path.stem] = {
                    'status': 'error',
                    'error': str(e)
                }
                error_count += 1
        
        # Create summary
        summary = {
            'total_videos': len(video_files),
            'successful': success_count,
            'failed': error_count,
            'results': results
        }
        
        # Save summary
        logger.info(f"\nSaving summary to {self.summary_path}")
        with open(self.summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Step 3 Complete: {success_count}/{len(video_files)} videos processed")
        logger.info(f"{'='*60}")
        
        return summary
    
    def _process_single_video(
        self,
        video_path: Path,
        step1_results: Dict
    ) -> Dict:
        """Process a single video file."""
        video_id = video_path.stem
        logger.info(f"Processing video_id: {video_id}")
        
        # Check if already processed (skip if not overwrite)
        output_path = self.config.visual_tags_folder / f"{video_id}.json"
        if output_path.exists() and not self.config.overwrite:
            logger.info(f"Skipping {video_id} (already processed)")
            return {
                'status': 'skipped',
                'reason': 'already_processed'
            }
        
        # Create temp directory for this video
        video_temp_dir = self.temp_frames_dir / video_id
        video_temp_dir.mkdir(exist_ok=True)
        logger.debug(f"Created temp directory: {video_temp_dir}")
        
        try:
            # Step 1: Extract keyframes
            logger.info("Step 3.1: Extracting keyframes...")
            keyframes = self.extractor.extract_keyframes(video_path, video_temp_dir)
            logger.info(f"Extracted {len(keyframes)} keyframes")
            logger.debug(f"First keyframe sample: {keyframes[0] if keyframes else 'None'}")
            
            if not keyframes:
                logger.warning("No keyframes extracted")
                return {
                    'status': 'error',
                    'error': 'no_keyframes_extracted'
                }
            
            # Step 2: Analyze with Qwen2-VL
            logger.info("Step 3.2: Analyzing frames with Qwen2-VL...")
            frame_paths = [Path(kf['path']) for kf in keyframes]
            logger.debug(f"Frame paths count: {len(frame_paths)}")
            
            vlm_results = self.analyzer.analyze_batch(frame_paths)
            logger.info(f"Qwen2-VL analysis complete: {len(vlm_results)} results")
            logger.debug(f"First VLM result sample: {vlm_results[0] if vlm_results else 'None'}")
            
            # Step 3: Combine results
            logger.info("Step 3.3: Combining results...")
            timeline = []
            for idx, (keyframe, vlm_result) in enumerate(zip(keyframes, vlm_results)):
                logger.debug(f"Processing frame {idx+1}/{len(keyframes)}")
                
                # Extract structured data from Qwen2-VL
                timeline_entry = {
                    'timestamp': float(keyframe['timestamp']),
                    'frame_type': str(keyframe['type']),
                    
                    # Rich semantic analysis from VLM
                    'objects': vlm_result.get('objects', []),
                    'people': vlm_result.get('people', {}),
                    'scene': vlm_result.get('scene', {}),
                    'activity': vlm_result.get('activity', ''),
                    'camera': vlm_result.get('camera', {}),
                    'mood': vlm_result.get('mood', ''),
                    'text_visible': vlm_result.get('text_visible', []),
                    
                    # OpenCV technical analysis
                    'technical': keyframe['technical'],
                    
                    # Quality notes from VLM
                    'quality_notes': vlm_result.get('quality_notes', ''),
                    
                    # Derived flags for compatibility
                    'has_person': vlm_result.get('people', {}).get('visible', False),
                    'has_face': vlm_result.get('people', {}).get('faces_visible', 0) > 0,
                    'shot_type': vlm_result.get('camera', {}).get('shot_type', 'unknown'),
                    
                    # LLM placeholders (to be filled in Step 5)
                    'roll_type': '',  # 'a-roll' or 'b-roll'
                    'importance_score': None,  # 0.0 - 1.0
                    'keep_in_edit': None  # True/False
                }
                
                timeline.append(timeline_entry)
            
            logger.debug(f"Timeline entries created: {len(timeline)}")
            logger.debug(f"First timeline entry sample: {timeline[0] if timeline else 'None'}")
            
            # Get metadata from Step 1
            video_metadata = step1_results.get(video_id, {})
            duration = float(video_metadata.get('metadata', {}).get('duration', 0))
            logger.debug(f"Video duration from Step 1: {duration}")
            
            # Step 4: Create visual tags JSON
            logger.info("Step 3.4: Creating visual tags JSON...")
            visual_tags = {
                'video_id': str(video_id),
                'video_path': str(video_path),
                'duration': duration,
                'total_keyframes': int(len(keyframes)),
                'analysis_model': 'CLIP ViT-B/32 + OpenCV',
                'timeline': timeline
            }
            
            logger.debug("Attempting to save JSON...")
            # Save visual tags
            logger.info(f"Saving visual tags to {output_path}")
            
            # Use compact format by default (single line, no indentation)
            indent = None if self.config.keyframe_config.compact_json else 2
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(visual_tags, f, indent=indent, ensure_ascii=False)
            
            logger.info(f"✓ Successfully saved visual tags for {video_id}")
            
            return {
                'status': 'success',
                'keyframes_extracted': len(keyframes),
                'output_file': str(output_path)
            }
            
        except Exception as e:
            logger.error(f"Error in _process_single_video for {video_id}: {e}", exc_info=True)
            return {
                'status': 'error',
                'error': str(e)
            }
            
        finally:
            # Always cleanup temp frames
            if self.config.keyframe_config.cleanup_temp:
                if video_temp_dir.exists():
                    logger.debug(f"Cleaning up temporary frames in {video_temp_dir}...")
                    shutil.rmtree(video_temp_dir)
                    logger.debug("Cleanup complete")
