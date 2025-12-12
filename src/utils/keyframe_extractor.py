"""Keyframe extraction with scene change detection."""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class KeyframeExtractor:
    """Extract keyframes using hybrid approach: interval + scene change detection."""
    
    def __init__(
        self,
        interval_fps: float = 0.4,
        scene_threshold: float = 0.5,
        motion_threshold: float = 5.0,
        min_frame_gap: float = 0.5,
        max_frame_gap: float = 3.0,
        max_frames: int = 25,
        adaptive_mode: bool = True,
        motion_check_fps: float = 4.0,
        scene_debounce_duration: float = 0.5,
        static_interval: float = 2.0
    ):
        """
        Initialize keyframe extractor with adaptive sampling.
        
        Args:
            interval_fps: Base frames per second (used only if adaptive_mode=False)
            scene_threshold: Scene change threshold (0.0-1.0, Bhattacharyya distance)
            motion_threshold: Motion magnitude threshold for adaptive sampling
            min_frame_gap: Minimum seconds between frames (prevent redundancy)
            max_frame_gap: Maximum seconds between frames (ensure coverage)
            max_frames: Maximum frames to extract per video
            adaptive_mode: Use motion-adaptive sampling instead of fixed intervals
            motion_check_fps: FPS for motion checking (lower = faster, e.g., 4 FPS)
            scene_debounce_duration: Seconds to persist before confirming scene change
            static_interval: Mandatory frame extraction every N seconds (e.g., 2.0s)
        """
        self.interval_fps = interval_fps
        self.scene_threshold = scene_threshold
        self.motion_threshold = motion_threshold
        self.min_frame_gap = min_frame_gap
        self.max_frame_gap = max_frame_gap
        self.max_frames = max_frames
        self.adaptive_mode = adaptive_mode
        self.motion_check_fps = motion_check_fps
        self.scene_debounce_duration = scene_debounce_duration
        self.static_interval = static_interval
        
        # Initialize face cascade once (reused across all frames)
        try:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'  # type: ignore
        except AttributeError:
            # Fallback for older OpenCV versions
            import os
            cascade_path = os.path.join(cv2.__path__[0], 'data', 'haarcascade_frontalface_default.xml')
        
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        if self.face_cascade.empty():
            logger.warning("Failed to load Haar Cascade, face detection will be disabled")
            self.face_cascade = None
    
    def extract_keyframes(
        self,
        video_path: Path,
        output_dir: Path
    ) -> List[dict]:
        """
        Extract keyframes using hybrid approach.
        
        Args:
            video_path: Path to video file
            output_dir: Directory to save extracted frames
            
        Returns:
            List of keyframe info dicts with timestamp, path, type, technical_data
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Step 1: Get timestamps (adaptive or fixed interval)
        logger.info(f"  → Extracting keyframes from {video_path.name}")
        
        if self.adaptive_mode:
            # Adaptive: Extract based on motion and scene changes together
            logger.info(f"  → Using adaptive motion-based sampling...")
            keyframe_timestamps, scene_changes = self._adaptive_keyframe_extraction(video_path)
            
            # Add mandatory static interval frames (every 2s)
            static_timestamps = self._get_static_interval_timestamps(video_path)
            logger.info(f"  → Adding {len(static_timestamps)} static interval frames (every {self.static_interval}s)")
            
            # Merge adaptive + static timestamps
            all_timestamps = sorted(set(keyframe_timestamps + static_timestamps))
            keyframe_timestamps = all_timestamps
            
            logger.info(f"  → Found {len(keyframe_timestamps)} total keyframes ({len(scene_changes)} scene changes)")
        else:
            # Legacy: Fixed interval + scene detection
            interval_timestamps = self._get_interval_timestamps(video_path)
            logger.info(f"  → Found {len(interval_timestamps)} interval frames")
            
            logger.info(f"  → Detecting scene changes...")
            scene_changes = self._detect_scene_changes(video_path)
            logger.info(f"  → Detected {len(scene_changes)} scene changes")
            
            keyframe_timestamps = sorted(set(interval_timestamps + scene_changes))
        
        # Step 2: Merge and deduplicate (only for legacy mode)
        if not self.adaptive_mode:
            keyframe_timestamps = sorted(set(keyframe_timestamps))
        
        # Step 3: Filter frames too close together
        filtered_timestamps = self._filter_close_frames(keyframe_timestamps)
        
        # Step 5: Limit to max frames
        if len(filtered_timestamps) > self.max_frames:
            # Keep evenly distributed frames
            step = len(filtered_timestamps) / self.max_frames
            filtered_timestamps = [
                filtered_timestamps[int(i * step)]
                for i in range(self.max_frames)
            ]
        
        logger.info(f"  → Extracting {len(filtered_timestamps)} keyframes total")
        
        # Step 6: Extract actual frames with technical analysis
        keyframes = self._extract_frames_with_analysis(
            video_path,
            filtered_timestamps,
            scene_changes,
            output_dir
        )
        
        logger.info(f"  ✓ Extracted {len(keyframes)} keyframes")
        
        return keyframes
    
    def _get_interval_timestamps(self, video_path: Path) -> List[float]:
        """Get timestamps at regular intervals."""
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        cap.release()
        
        if duration == 0:
            return []
        
        # Calculate interval timestamps
        interval = 1.0 / self.interval_fps if self.interval_fps > 0 else 2.5
        timestamps = []
        t = 0.0
        while t < duration:
            timestamps.append(t)
            t += interval
        
        return timestamps
    
    def _get_static_interval_timestamps(self, video_path: Path) -> List[float]:
        """
        Get timestamps at mandatory static intervals (e.g., every 2 seconds).
        Ensures comprehensive coverage regardless of motion/scene changes.
        
        Args:
            video_path: Path to video file
            
        Returns:
            List of timestamps at regular intervals
        """
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        cap.release()
        
        if duration == 0:
            return []
        
        # Generate timestamps at static_interval (e.g., 0s, 2s, 4s, 6s, ...)
        timestamps = []
        t = 0.0
        while t < duration:
            timestamps.append(t)
            t += self.static_interval
        
        return timestamps
    
    def _adaptive_keyframe_extraction(self, video_path: Path) -> Tuple[List[float], List[float]]:
        """
        Extract keyframes adaptively based on motion and scene changes.
        Uses reduced FPS for motion checking (faster processing).
        Returns more frames during high-motion periods, fewer during static scenes.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Tuple of (keyframe_timestamps, scene_change_timestamps)
        """
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        if fps == 0:
            cap.release()
            return [], []
        
        keyframe_timestamps = []
        scene_changes = []
        prev_hsv = None
        prev_gray = None
        prev_timestamp = -999.0  # Force first frame
        frame_count = 0
        
        # Calculate frame skip for motion checking (e.g., check every 1/4s instead of every frame)
        frame_skip = max(1, int(fps / self.motion_check_fps))
        
        # Scene change debounce tracking
        potential_scene_change_start = None
        scene_confirmed = False
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            timestamp = frame_count / fps
            
            # Only process frames at motion_check_fps intervals
            if frame_count % frame_skip != 0:
                frame_count += 1
                continue
            
            # Resize frame for faster processing (480p is enough for scene detection)
            height = frame.shape[0]
            if height > 480:
                scale = 480 / height
                small_frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            else:
                small_frame = frame
            
            # Convert to HSV and grayscale for scene detection
            hsv = cv2.cvtColor(small_frame, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)
            
            should_extract = False
            is_scene_change = False
            
            if prev_hsv is not None and prev_gray is not None:
                # Calculate scene change using HSV hue histogram + Bhattacharyya + SSIM
                scene_score = self._calculate_scene_change_score(prev_hsv, hsv, prev_gray, gray)
                
                # Calculate motion magnitude (frame-to-frame difference)
                motion = self._calculate_motion_magnitude(prev_gray, gray)
                
                # Scene change detection with debouncing
                if scene_score > self.scene_threshold:
                    if potential_scene_change_start is None:
                        # Start of potential scene change
                        potential_scene_change_start = timestamp
                        scene_confirmed = False
                    elif not scene_confirmed and (timestamp - potential_scene_change_start) >= self.scene_debounce_duration:
                        # Scene change persisted long enough, confirm it
                        should_extract = True
                        is_scene_change = True
                        scene_confirmed = True
                        logger.debug(f"Scene change confirmed at {timestamp:.2f}s (score: {scene_score:.3f})")
                else:
                    # Reset debounce if scene returns to normal
                    potential_scene_change_start = None
                    scene_confirmed = False
                
                # Motion-based extraction (independent of scene changes)
                if motion > self.motion_threshold:
                    # During motion, extract every min_frame_gap seconds
                    if timestamp - prev_timestamp >= self.min_frame_gap:
                        should_extract = True
                else:
                    # During static scenes, extract every max_frame_gap seconds
                    if timestamp - prev_timestamp >= self.max_frame_gap:
                        should_extract = True
            
            else:
                # Always extract first frame
                should_extract = True
            
            if should_extract:
                keyframe_timestamps.append(timestamp)
                if is_scene_change:
                    scene_changes.append(timestamp)
                prev_timestamp = timestamp
            
            prev_hsv = hsv
            prev_gray = gray
            frame_count += 1
        
        cap.release()
        logger.info(f"  → Adaptive extraction: {len(keyframe_timestamps)} frames, "
                   f"{len(scene_changes)} scene changes, "
                   f"avg interval: {(keyframe_timestamps[-1] / len(keyframe_timestamps) if keyframe_timestamps else 0):.2f}s")
        
        return keyframe_timestamps, scene_changes
    
    def _calculate_scene_change_score(
        self,
        prev_hsv: np.ndarray,
        curr_hsv: np.ndarray,
        prev_gray: np.ndarray,
        curr_gray: np.ndarray
    ) -> float:
        """
        Calculate scene change score using HSV hue histogram + Bhattacharyya + SSIM.
        More robust than grayscale chi-square, reduces false positives.
        
        Args:
            prev_hsv: Previous frame in HSV color space
            curr_hsv: Current frame in HSV color space
            prev_gray: Previous frame in grayscale
            curr_gray: Current frame in grayscale
            
        Returns:
            Scene change score (0.0-1.0+, higher = more different)
        """
        # 1. HSV Hue histogram comparison (color-based scene detection)
        prev_hue = prev_hsv[:, :, 0]
        curr_hue = curr_hsv[:, :, 0]
        
        # Calculate hue histograms
        hist_prev = cv2.calcHist([prev_hue], [0], None, [180], [0, 180])
        hist_curr = cv2.calcHist([curr_hue], [0], None, [180], [0, 180])
        
        # Normalize
        cv2.normalize(hist_prev, hist_prev, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        cv2.normalize(hist_curr, hist_curr, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        
        # Bhattacharyya distance (0 = identical, 1 = completely different)
        bhattacharyya = cv2.compareHist(hist_prev, hist_curr, cv2.HISTCMP_BHATTACHARYYA)
        
        # 2. SSIM (Structural Similarity Index) for structural changes
        # Resize for faster computation
        h, w = prev_gray.shape
        if h > 240:
            scale = 240 / h
            prev_small = cv2.resize(prev_gray, None, fx=scale, fy=scale)
            curr_small = cv2.resize(curr_gray, None, fx=scale, fy=scale)
        else:
            prev_small = prev_gray
            curr_small = curr_gray
        
        # Calculate SSIM (1.0 = identical, 0.0 = completely different)
        # Using simple mean squared error as SSIM approximation (faster)
        mse = np.mean((prev_small.astype(float) - curr_small.astype(float)) ** 2)
        ssim_inverse = min(1.0, mse / 10000.0)  # Normalize to 0-1 range
        
        # 3. Combine scores (weighted average)
        # Bhattacharyya: 70% weight (color changes are primary indicator)
        # SSIM inverse: 30% weight (structural changes secondary)
        scene_score = (0.7 * bhattacharyya) + (0.3 * ssim_inverse)
        
        return float(scene_score)
    
    def _calculate_motion_magnitude(self, frame1: np.ndarray, frame2: np.ndarray) -> float:
        """
        Calculate motion magnitude between two frames.
        Higher value = more motion/change.
        
        Args:
            frame1: First grayscale frame
            frame2: Second grayscale frame
            
        Returns:
            Motion magnitude (mean absolute difference)
        """
        # Calculate absolute difference
        diff = cv2.absdiff(frame1, frame2)
        
        # Return mean absolute difference
        return float(diff.mean())
    
    def _detect_scene_changes(self, video_path: Path) -> List[float]:
        """Detect scene changes using HSV histogram + Bhattacharyya + SSIM with debouncing."""
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        if fps == 0:
            cap.release()
            return []
        
        scene_changes = []
        prev_hsv = None
        prev_gray = None
        frame_count = 0
        
        # Scene change debounce tracking
        potential_scene_change_start = None
        scene_confirmed = False
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            timestamp = frame_count / fps
            
            # Convert to HSV and grayscale
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            if prev_hsv is not None and prev_gray is not None:
                # Calculate scene change score
                scene_score = self._calculate_scene_change_score(prev_hsv, hsv, prev_gray, gray)
                
                # Debouncing logic: require persistence before confirming
                if scene_score > self.scene_threshold:
                    if potential_scene_change_start is None:
                        potential_scene_change_start = timestamp
                        scene_confirmed = False
                    elif not scene_confirmed and (timestamp - potential_scene_change_start) >= self.scene_debounce_duration:
                        # Scene change persisted long enough
                        scene_changes.append(timestamp)
                        scene_confirmed = True
                else:
                    # Reset if scene returns to normal
                    potential_scene_change_start = None
                    scene_confirmed = False
            
            prev_hsv = hsv
            prev_gray = gray
            frame_count += 1
        
        cap.release()
        return scene_changes
    
    def _filter_close_frames(self, timestamps: List[float]) -> List[float]:
        """Filter out frames that are too close together."""
        if not timestamps:
            return []
        
        filtered = [timestamps[0]]
        for ts in timestamps[1:]:
            if ts - filtered[-1] >= self.min_frame_gap:
                filtered.append(ts)
        
        return filtered
    
    def _extract_frames_with_analysis(
        self,
        video_path: Path,
        timestamps: List[float],
        scene_changes: List[float],
        output_dir: Path
    ) -> List[dict]:
        """Extract frames and perform technical analysis."""
        cap = cv2.VideoCapture(str(video_path))
        keyframes = []
        
        for idx, timestamp in enumerate(timestamps):
            # Seek to timestamp
            cap.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
            ret, frame = cap.read()
            
            if not ret:
                continue
            
            # Determine frame type
            frame_type = 'scene_change' if timestamp in scene_changes else 'interval'
            
            # Technical analysis using OpenCV
            technical_data = self._analyze_frame_technical(frame)
            
            # Save frame as JPEG
            frame_filename = f"frame_{idx:04d}_{timestamp:.2f}s.jpg"
            frame_path = output_dir / frame_filename
            cv2.imwrite(
                str(frame_path),
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, 85]
            )
            
            keyframes.append({
                'timestamp': timestamp,
                'path': str(frame_path),
                'type': frame_type,
                'technical': technical_data
            })
        
        cap.release()
        return keyframes
    
    def _analyze_frame_technical(self, frame: np.ndarray) -> dict:
        """Perform technical analysis using OpenCV."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Face detection (use pre-initialized cascade)
        faces = []
        if self.face_cascade is not None:
            faces = self.face_cascade.detectMultiScale(gray, 1.1, 4)
        
        # Brightness analysis
        brightness = float(gray.mean())
        
        # Blur detection (Laplacian variance)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        is_blurry = laplacian_var < 100
        
        # Edge detection for complexity
        edges = cv2.Canny(gray, 50, 150)
        edge_density = (edges > 0).sum() / edges.size
        
        # Ensure all values are JSON-serializable native Python types
        result = {
            'has_face': bool(len(faces) > 0),
            'face_count': int(len(faces)),
            'brightness': float(brightness),
            'is_blurry': bool(is_blurry),
            'blur_score': float(laplacian_var),
            'edge_density': float(edge_density),
            'resolution': f"{frame.shape[1]}x{frame.shape[0]}"
        }
        
        logger.debug(f"Technical analysis result types: {[(k, type(v).__name__) for k, v in result.items()]}")
        return result
