"""Step 3: Visual Tagging Pipeline - Extract keyframes and analyze with VLM."""

import json
import logging
from pathlib import Path
from typing import Dict, Optional
import shutil
from tqdm import tqdm
import torch

from config import Config, PipelineConfig
from utils.keyframe_extractor import KeyframeExtractor
from vision.qwen2vl_analyzer import Qwen2VLAnalyzer
from vision.nvidia_analyzer import NVIDIAAnalyzer

logger = logging.getLogger(__name__)


class Step3VisualTagging:
    """Step 3: Extract keyframes and generate visual tags using vision models."""
    
    def __init__(self, config: PipelineConfig):
        """Initialize visual tagging pipeline."""
        self.config = config
        
        # Initialize keyframe extractor with adaptive mode
        kf_config = config.keyframe_config
        self.extractor = KeyframeExtractor(
            interval_fps=kf_config.interval_fps,
            scene_threshold=0.5,  # Bhattacharyya threshold (0.0-1.0)
            motion_threshold=5.0,  # Motion sensitivity
            min_frame_gap=0.5,  # Extract every 0.5s during high motion
            max_frame_gap=3.0,  # Extract at least every 3s during static scenes
            max_frames=kf_config.max_frames_per_video,
            adaptive_mode=True,  # Enable adaptive sampling
            motion_check_fps=4.0,  # Check motion at 4 FPS (faster)
            scene_debounce_duration=0.5,  # Require 0.5s persistence for scene changes
            static_interval=2.0  # Mandatory frame every 2 seconds
        )
        
        # Don't initialize VLM analyzer yet - lazy load only when needed
        self.analyzer = None
        self._device = None
        self._model_type = config.vision_config.model_type
        
        # Determine device for VLM (but don't load model yet)
        import torch
        device = config.whisper_config.device
        if self._model_type == 'qwen2vl' and device == 'cuda' and not torch.cuda.is_available():
            raise RuntimeError(
                "CUDA requested for Step 3 but no GPU is available. Re-run with --device cpu if you want a CPU execution."
            )
        self._device = device
        
        # Temp frames directory
        self.temp_frames_dir = config.output_folder / "temp_frames"
        self.temp_frames_dir.mkdir(exist_ok=True)
        
        # Track processed videos
        self.summary_path = config.metadata_folder / "step3_summary.json"
    
    def _ensure_analyzer_loaded(self):
        """Lazy load VLM analyzer only when needed (Phase 3b or 'all')."""
        if self.analyzer is None:
            vision_cfg = self.config.vision_config
            
            if self._model_type == 'nvidia':
                # Load NVIDIA API analyzer
                if not vision_cfg.nvidia_api_key:
                    raise ValueError(
                        "NVIDIA API key is required. Set it via --nvidia-api-key or in config"
                    )
                logger.info(f"Initializing NVIDIA API analyzer: {vision_cfg.nvidia_model_name}")
                self.analyzer = NVIDIAAnalyzer(
                    api_key=vision_cfg.nvidia_api_key,
                    model_name=vision_cfg.nvidia_model_name
                )
                logger.info("✓ NVIDIA analyzer initialized successfully")
                
            elif self._model_type == 'qwen2vl':
                # Load local Qwen2-VL model
                logger.info(f"Loading Qwen2-VL model: {vision_cfg.qwen_model_name} on {self._device}")
                self.analyzer = Qwen2VLAnalyzer(
                    model_name=vision_cfg.qwen_model_name,
                    device=self._device,
                    use_quantization=vision_cfg.use_quantization
                )
                logger.info("✓ Qwen2-VL model loaded successfully")
                
            else:
                raise ValueError(f"Unknown vision model type: {self._model_type}")
    
    def process(self, step1_results: Optional[Dict] = None, phase: str = 'all') -> Dict:
        """
        Process all videos for visual tagging.
        
        Args:
            step1_results: Optional results from Step 1 (for metadata)
            phase: Processing phase - 'all', '3a' (extract frames only), or '3b' (VLM analysis only)
            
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
        
        # Validate phase parameter
        if phase not in ['all', '3a', '3b']:
            raise ValueError(f"Invalid phase: {phase}. Must be 'all', '3a', or '3b'")
        
        logger.info(f"Processing phase: {phase}")
        if phase == '3a':
            logger.info("Phase 3a: Frame extraction only (no VLM analysis)")
        elif phase == '3b':
            logger.info("Phase 3b: VLM analysis only (using pre-extracted frames)")
        else:
            logger.info("Phase 'all': Complete processing (frame extraction + VLM analysis)")
        
        # Process each video
        results = {}
        success_count = 0
        error_count = 0
        
        # Use tqdm progress bar for video processing
        with tqdm(total=len(video_files), desc=f"Step 3 ({phase})", unit="video") as pbar:
            for video_idx, video_path in enumerate(video_files, 1):
                try:
                    pbar.set_description(f"Step 3 ({phase}): {video_path.name}")
                    
                    result = self._process_single_video(video_path, step1_results, phase=phase)
                    results[video_path.stem] = result
                    
                    if result.get('status') == 'success':
                        success_count += 1
                    else:
                        error_count += 1
                    
                    # Force garbage collection and CUDA cache cleanup after each video
                    if self.analyzer is not None and torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    
                    pbar.update(1)
                        
                except Exception as e:
                    logger.error(f"Error processing {video_path.name}: {e}")
                    results[video_path.stem] = {
                        'status': 'error',
                        'error': str(e)
                    }
                    error_count += 1
                    pbar.update(1)
        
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
        step1_results: Dict,
        phase: str = 'all'
    ) -> Dict:
        """
        Process a single video file.
        
        Args:
            video_path: Path to video file
            step1_results: Results from Step 1
            phase: Processing phase - 'all', '3a' (extract frames), or '3b' (VLM analysis)
        """
        video_id = video_path.stem
        logger.info(f"Processing video_id: {video_id} (phase: {phase})")
        
        # Phase 3a: Extract frames only
        if phase == '3a':
            return self._extract_frames_only(video_path, video_id)
        
        # Phase 3b: VLM analysis only (requires pre-extracted frames)
        elif phase == '3b':
            return self._analyze_frames_only(video_path, video_id, step1_results)
        
        # Phase 'all': Complete processing
        else:
            return self._process_full_pipeline(video_path, video_id, step1_results)
    
    def _extract_frames_only(self, video_path: Path, video_id: str) -> Dict:
        """Phase 3a: Extract keyframes only (no VLM analysis)."""
        logger.info("Phase 3a: Extracting keyframes only...")
        
        # Create temp directory for this video
        video_temp_dir = self.temp_frames_dir / video_id
        video_temp_dir.mkdir(exist_ok=True)
        
        try:
            # Extract keyframes
            logger.info("Extracting keyframes...")
            keyframes = self.extractor.extract_keyframes(video_path, video_temp_dir)
            logger.info(f"✓ Extracted {len(keyframes)} keyframes to {video_temp_dir}")
            
            if not keyframes:
                logger.warning("No keyframes extracted")
                return {
                    'status': 'error',
                    'error': 'no_keyframes_extracted'
                }
            
            # Save keyframe metadata for Phase 3b
            metadata_path = video_temp_dir / "keyframes_metadata.json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(keyframes, f, indent=2, ensure_ascii=False)
            logger.info(f"✓ Saved keyframe metadata to {metadata_path}")
            
            return {
                'status': 'success',
                'phase': '3a',
                'keyframes_extracted': len(keyframes),
                'frames_directory': str(video_temp_dir),
                'metadata_file': str(metadata_path)
            }
            
        except Exception as e:
            logger.error(f"Error extracting frames for {video_id}: {e}", exc_info=True)
            return {
                'status': 'error',
                'phase': '3a',
                'error': str(e)
            }
    
    def _analyze_frames_only(self, video_path: Path, video_id: str, step1_results: Dict) -> Dict:
        """Phase 3b: VLM analysis only (requires pre-extracted frames)."""
        logger.info("Phase 3b: VLM analysis only (using pre-extracted frames)...")
        
        # Ensure VLM analyzer is loaded
        self._ensure_analyzer_loaded()
        
        # Check for pre-extracted frames
        video_temp_dir = self.temp_frames_dir / video_id
        metadata_path = video_temp_dir / "keyframes_metadata.json"
        
        if not video_temp_dir.exists() or not metadata_path.exists():
            logger.error(f"No pre-extracted frames found for {video_id}. Run Phase 3a first!")
            return {
                'status': 'error',
                'phase': '3b',
                'error': 'no_pre_extracted_frames',
                'message': f'Expected frames in {video_temp_dir}. Run --phase 3a first.'
            }
        
        # Check if already processed (skip if not overwrite)
        output_path = self.config.visual_tags_folder / f"{video_id}.json"
        if output_path.exists() and not self.config.overwrite:
            logger.info(f"Skipping {video_id} (already processed)")
            return {
                'status': 'skipped',
                'phase': '3b',
                'reason': 'already_processed'
            }
        
        try:
            # Analyze with Qwen2-VL
            logger.info(f"Loading keyframe metadata from {metadata_path}")
            with open(metadata_path, 'r', encoding='utf-8') as f:
                keyframes = json.load(f)
            logger.info(f"Loaded metadata for {len(keyframes)} keyframes")
            
            # Analyze with Qwen2-VL (parallel processing with 2-3 workers)
            logger.info("Analyzing frames with Qwen2-VL (parallel processing)...")
            frame_paths = [Path(kf['path']) for kf in keyframes]
            
            # Build video-level context from Step 1 metadata
            video_meta = step1_results.get('results', {}).get(video_id, {}).get('metadata', {})
            video_context = {
                'duration': video_meta.get('duration', 0),
                'width': video_meta.get('width', 0),
                'height': video_meta.get('height', 0),
                'fps': video_meta.get('fps', 0),
                'total_frames': len(keyframes),
                'scene_changes': sum(1 for kf in keyframes if kf.get('type') == 'scene_change'),
                'motion_frames': sum(1 for kf in keyframes if kf.get('type') == 'motion')
            }
            
            # Build frame-level contexts
            frame_contexts = []
            for idx, kf in enumerate(keyframes, 1):
                frame_ctx = {
                    'frame_number': idx,
                    'total_frames': len(keyframes),
                    'timestamp': kf.get('timestamp', 0),
                    'frame_type': kf.get('type', 'unknown'),
                    'is_blurry': kf.get('technical', {}).get('is_blurry', False)
                }
                frame_contexts.append(frame_ctx)
            
            # TEMP: Use 2 workers - ThreadPoolExecutor + GPU has GIL issues causing 75s/frame slowdown
            max_workers = 2
            vlm_results = self.analyzer.analyze_batch(
                frame_paths, 
                max_workers=max_workers,
                video_context=video_context,
                frame_contexts=frame_contexts
            )
            logger.info(f"✓ Qwen2-VL analysis complete: {len(vlm_results)} results")
            
            # Combine results and save
            return self._save_visual_tags(video_id, video_path, keyframes, vlm_results, step1_results, output_path)
            
        except Exception as e:
            logger.error(f"Error analyzing frames for {video_id}: {e}", exc_info=True)
            return {
                'status': 'error',
                'phase': '3b',
                'error': str(e)
            }
    
    def _process_full_pipeline(self, video_path: Path, video_id: str, step1_results: Dict) -> Dict:
        """Phase 'all': Complete pipeline (extract frames + VLM analysis)."""
        logger.info("Processing complete pipeline (extract + analyze)...")
        
        # Ensure VLM analyzer is loaded
        self._ensure_analyzer_loaded()
        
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
        
        try:
            # Step 1: Extract keyframes
            logger.info("Step 3.1: Extracting keyframes...")
            keyframes = self.extractor.extract_keyframes(video_path, video_temp_dir)
            logger.info(f"✓ Extracted {len(keyframes)} keyframes")
            
            if not keyframes:
                logger.warning("No keyframes extracted")
                return {
                    'status': 'error',
                    'error': 'no_keyframes_extracted'
                }
            
            # Step 2: Analyze with Qwen2-VL (parallel processing)
            logger.info("Step 3.2: Analyzing frames with Qwen2-VL (parallel processing)...")
            frame_paths = [Path(kf['path']) for kf in keyframes]
            
            # Build video-level context from Step 1 metadata
            video_meta = step1_results.get('results', {}).get(video_id, {}).get('metadata', {})
            video_context = {
                'duration': video_meta.get('duration', 0),
                'width': video_meta.get('width', 0),
                'height': video_meta.get('height', 0),
                'fps': video_meta.get('fps', 0),
                'total_frames': len(keyframes),
                'scene_changes': sum(1 for kf in keyframes if kf.get('type') == 'scene_change'),
                'motion_frames': sum(1 for kf in keyframes if kf.get('type') == 'motion')
            }
            
            # Build frame-level contexts
            frame_contexts = []
            for idx, kf in enumerate(keyframes, 1):
                frame_ctx = {
                    'frame_number': idx,
                    'total_frames': len(keyframes),
                    'timestamp': kf.get('timestamp', 0),
                    'frame_type': kf.get('type', 'unknown'),
                    'is_blurry': kf.get('technical', {}).get('is_blurry', False)
                }
                frame_contexts.append(frame_ctx)
            
            # Call analyzer (different signatures for Qwen2VL vs NVIDIA)
            if self._model_type == 'nvidia':
                # NVIDIA API: sequential processing, no max_workers
                vlm_results = self.analyzer.analyze_batch(
                    frame_paths,
                    video_context=video_context
                )
                logger.info(f"✓ NVIDIA API analysis complete: {len(vlm_results)} results")
            else:
                # Qwen2VL: Use 1 worker (ThreadPoolExecutor + GPU has GIL issues)
                max_workers = 1
                vlm_results = self.analyzer.analyze_batch(
                    frame_paths, 
                    max_workers=max_workers,
                    video_context=video_context,
                    frame_contexts=frame_contexts
                )
                logger.info(f"✓ Qwen2-VL analysis complete: {len(vlm_results)} results")
            
            # Step 3: Save visual tags
            return self._save_visual_tags(video_id, video_path, keyframes, vlm_results, step1_results, output_path)
            
        except Exception as e:
            logger.error(f"Error in full pipeline for {video_id}: {e}", exc_info=True)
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
    
    def _save_visual_tags(
        self,
        video_id: str,
        video_path: Path,
        keyframes: list,
        vlm_results: list,
        step1_results: Dict,
        output_path: Path
    ) -> Dict:
        """Combine VLM results with keyframes and save visual tags JSON."""
        logger.info("Combining results and saving visual tags...")
        
        # Combine results
        timeline = []
        for keyframe, vlm_result in zip(keyframes, vlm_results):
            # Extract structured data from Qwen2-VL
            timeline_entry = {
                'timestamp': float(keyframe['timestamp']),
                'frame_type': str(keyframe['type']),
                
                # Rich semantic analysis from VLM
                'description': vlm_result.get('description', ''),
                'people': vlm_result.get('people', {}),
                'scene': vlm_result.get('scene', {}),
                'camera': vlm_result.get('camera', {}),
                'mood': vlm_result.get('mood', ''),
                'text_content': vlm_result.get('text_content', {}),
                
                # OpenCV technical analysis
                'technical': keyframe['technical'],
                
                # Shot type extracted for convenience
                'shot_type': vlm_result.get('camera', {}).get('shot_type', 'unknown'),
                
                # LLM placeholder (to be filled in Step 5)
                'keep_in_edit': None  # True/False
            }
            
            timeline.append(timeline_entry)
        
        # Get metadata from Step 1
        video_metadata = step1_results.get('results', {}).get(video_id, {})
        metadata = video_metadata.get('metadata', {})
        duration = float(metadata.get('duration', 0))
        
        # Create visual tags JSON
        visual_tags = {
            'video_id': str(video_id),
            'video_path': str(video_path),
            'total_keyframes': int(len(keyframes)),
            'analysis_model': 'Qwen2-VL-2B-Instruct + OpenCV',
            # Include video metadata for downstream steps
            'duration': duration,
            'width': metadata.get('width', 0),
            'height': metadata.get('height', 0),
            'fps': metadata.get('fps', 0),
            'codec': metadata.get('codec', 'unknown'),
            'bitrate': metadata.get('bitrate', 0),
            'timeline': timeline
        }
        
        # Save visual tags
        logger.info(f"Saving visual tags to {output_path}")
        indent = None if self.config.keyframe_config.compact_json else 2
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(visual_tags, f, indent=indent, ensure_ascii=False)
        
        logger.info(f"✓ Successfully saved visual tags for {video_id}")
        
        # Save visual tags
        logger.info(f"Saving visual tags to {output_path}")
        indent = None if self.config.keyframe_config.compact_json else 2
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(visual_tags, f, indent=indent, ensure_ascii=False)
        
        logger.info(f"✓ Successfully saved visual tags for {video_id}")
        
        return {
            'status': 'success',
            'keyframes_extracted': len(keyframes),
            'output_file': str(output_path)
        }


