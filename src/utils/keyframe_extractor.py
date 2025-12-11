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
        scene_threshold: float = 30.0,
        min_frame_gap: float = 1.0,
        max_frames: int = 25
    ):
        """
        Initialize keyframe extractor.
        
        Args:
            interval_fps: Frames per second for interval extraction (0.4 = every 2.5s)
            scene_threshold: Histogram difference threshold for scene changes
            min_frame_gap: Minimum seconds between frames
            max_frames: Maximum frames to extract per video
        """
        self.interval_fps = interval_fps
        self.scene_threshold = scene_threshold
        self.min_frame_gap = min_frame_gap
        self.max_frames = max_frames
    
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
        
        # Step 1: Get interval-based timestamps
        logger.info(f"  → Extracting keyframes from {video_path.name}")
        interval_timestamps = self._get_interval_timestamps(video_path)
        logger.info(f"  → Found {len(interval_timestamps)} interval frames")
        
        # Step 2: Detect scene changes
        logger.info(f"  → Detecting scene changes...")
        scene_changes = self._detect_scene_changes(video_path)
        logger.info(f"  → Detected {len(scene_changes)} scene changes")
        
        # Step 3: Merge and deduplicate
        all_timestamps = sorted(set(interval_timestamps + scene_changes))
        
        # Step 4: Filter frames too close together
        filtered_timestamps = self._filter_close_frames(all_timestamps)
        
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
    
    def _detect_scene_changes(self, video_path: Path) -> List[float]:
        """Detect scene changes using histogram difference."""
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        if fps == 0:
            cap.release()
            return []
        
        scene_changes = []
        prev_gray = None
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Convert to grayscale for comparison
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            if prev_gray is not None:
                # Calculate histogram difference
                hist_diff = self._calculate_histogram_difference(prev_gray, gray)
                
                if hist_diff > self.scene_threshold:
                    timestamp = frame_count / fps
                    scene_changes.append(timestamp)
            
            prev_gray = gray
            frame_count += 1
        
        cap.release()
        return scene_changes
    
    def _calculate_histogram_difference(
        self,
        frame1: np.ndarray,
        frame2: np.ndarray
    ) -> float:
        """Compare histograms of two grayscale frames."""
        # Calculate histograms
        hist1 = cv2.calcHist([frame1], [0], None, [256], [0, 256])
        hist2 = cv2.calcHist([frame2], [0], None, [256], [0, 256])
        
        # Normalize
        cv2.normalize(hist1, hist1, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        cv2.normalize(hist2, hist2, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        
        # Compare using chi-square (higher = more different)
        diff = cv2.compareHist(hist1, hist2, cv2.HISTCMP_CHISQR)
        
        return diff
    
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
        
        # Face detection
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        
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
