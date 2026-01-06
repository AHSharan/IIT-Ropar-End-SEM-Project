"""NVIDIA API-based visual analysis using Llama 3.2 90B Vision model."""

import base64
import json
import logging
import requests
from pathlib import Path
from typing import Dict, Optional, Union
from PIL import Image

logger = logging.getLogger(__name__)


class NVIDIAAnalyzer:
    """
    NVIDIA API vision-language model for comprehensive scene analysis.
    Uses Llama 3.2 90B Vision Instruct model via NVIDIA NIM API.
    """
    
    def __init__(
        self,
        api_key: str,
        model_name: str = "meta/llama-3.2-90b-vision-instruct",
        confidence_threshold: float = 0.7
    ):
        """
        Initialize NVIDIA API analyzer.
        
        Args:
            api_key: NVIDIA API key
            model_name: Model identifier (default: llama-3.2-90b-vision-instruct)
            confidence_threshold: Minimum confidence for detections (not used currently)
        """
        self.api_key = api_key
        self.model = model_name
        self.invoke_url = "https://integrate.api.nvidia.com/v1/chat/completions"
        
        logger.info(f"Initialized NVIDIA analyzer with model: {model_name}")
        
        # Analysis prompt template - Llama 3.2 works better with explicit JSON instructions
        self.analysis_prompt = """You are a video frame analysis system. Analyze this frame and return ONLY a JSON object with no additional text or markdown.

Return this exact structure:
{
  "description": "2-3 sentence description of what's happening",
  "people": {
    "count": 0,
    "visible": false,
    "faces_visible": 0,
    "actions": [],
    "expressions": []
  },
  "scene": {
    "location_type": "bedroom/office/street/etc",
    "indoor_outdoor": "indoor/outdoor",
    "lighting": "natural/artificial/dim",
    "time_of_day": "day/night/unknown",
    "description": "background and environment details"
  },
  "camera": {
    "shot_type": "close-up/medium-shot/wide-shot",
    "angle": "eye-level/high-angle/low-angle",
    "movement": "static/panning/handheld"
  },
  "mood": "emotional tone"
}

CRITICAL: Return ONLY the JSON object. Do not include markdown code blocks, explanations, or any text before or after the JSON."""
    
    def encode_image(self, image_path: Union[Path, str]) -> str:
        """
        Encode image to base64.
        
        Args:
            image_path: Path to image file
            
        Returns:
            Base64 encoded string
        """
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    
    def build_prompt(self, video_context: Optional[Dict] = None, frame_context: Optional[Dict] = None) -> str:
        """
        Build analysis prompt with optional video/frame context.
        
        Args:
            video_context: Dict with video-level info (duration, resolution, fps, total_frames, etc.)
            frame_context: Dict with frame-level info (frame_number, timestamp, frame_type, etc.)
            
        Returns:
            Complete prompt string with context prepended
        """
        context_lines = []
        
        # Add video-level context
        if video_context:
            duration = video_context.get('duration')
            width = video_context.get('width')
            height = video_context.get('height')
            fps = video_context.get('fps')
            total_frames = video_context.get('total_frames')
            scene_changes = video_context.get('scene_changes', 0)
            motion_frames = video_context.get('motion_frames', 0)
            
            if duration and width and height:
                context_lines.append(f"Video: {duration:.1f}s, {width}x{height}, {fps:.0f}fps")
            if total_frames:
                context_lines.append(f"Total keyframes: {total_frames} ({scene_changes} scene changes, {motion_frames} motion moments)")
        
        # Add frame-level context
        if frame_context:
            frame_num = frame_context.get('frame_number')
            total = frame_context.get('total_frames')
            timestamp = frame_context.get('timestamp')
            frame_type = frame_context.get('frame_type')
            is_blurry = frame_context.get('is_blurry', False)
            
            if frame_num and total:
                context_line = f"Frame {frame_num}/{total}"
                if timestamp is not None:
                    context_line += f" at {timestamp:.1f}s"
                if frame_type:
                    context_line += f" ({frame_type})"
                context_lines.append(context_line)
            
            if is_blurry:
                context_lines.append("Quality: Slightly blurry")
        
        # Build final prompt
        if context_lines:
            context_block = "\n".join(context_lines) + "\n\n"
            return context_block + self.analysis_prompt
        else:
            return self.analysis_prompt
    
    def analyze_frame(self, frame_path: Union[Path, str], video_context: Optional[Dict] = None, frame_context: Optional[Dict] = None) -> Dict:
        """
        Analyze a single video frame with NVIDIA API.
        
        Args:
            frame_path: Path to frame image file
            video_context: Optional video-level metadata
            frame_context: Optional frame-level metadata
            
        Returns:
            Dict with comprehensive scene analysis
        """
        import time
        t_start = time.time()
        
        try:
            frame_path = Path(frame_path)
            
            # Encode image to base64
            base64_image = self.encode_image(frame_path)
            
            # Build prompt with context
            prompt = self.build_prompt(video_context, frame_context)
            
            # Prepare API request
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a JSON-only API. Return only valid JSON objects with no additional text, explanations, or markdown formatting."
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}"
                                }
                            }
                        ]
                    }
                ],
                "max_tokens": 512,
                "temperature": 0.1,  # Very low for strict JSON formatting
                "top_p": 0.7,
                "stream": False
            }
            
            # Make API call
            response = requests.post(self.invoke_url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            
            # Extract content
            if 'choices' in result and len(result['choices']) > 0:
                output_text = result['choices'][0]['message']['content']
            else:
                raise ValueError(f"Unexpected API response format: {result}")
            
            # Log raw response for debugging
            if not output_text or not output_text.strip():
                logger.error(f"Empty response from NVIDIA API. Full result: {result}")
                return self._default_response(frame_path)
            
            logger.debug(f"NVIDIA API response (first 200 chars): {output_text[:200]}")
            
            # Parse JSON response
            analysis = self._parse_json_response(output_text)
            
            # Add metadata
            analysis["frame_path"] = frame_path.as_posix()
            analysis["model"] = "nvidia-llama-3.2-90b-vision"
            
            elapsed = time.time() - t_start
            logger.debug(f"Frame analysis completed in {elapsed:.2f}s")
            
            return analysis
            
        except requests.exceptions.RequestException as e:
            logger.error(f"NVIDIA API request failed: {e}")
            return self._default_response(frame_path)
        except Exception as e:
            logger.error(f"Frame analysis failed for {frame_path}: {e}")
            return self._default_response(frame_path)
    
    def _parse_json_response(self, text: str) -> Dict:
        """
        Parse JSON from model output, handling markdown code blocks.
        
        Args:
            text: Raw model output
            
        Returns:
            Parsed JSON dict
        """
        if not text or not text.strip():
            logger.warning("Empty text provided to _parse_json_response")
            return self._default_response()
        
        # Strip markdown code blocks if present
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]  # Remove ```json
        elif text.startswith("```"):
            text = text[3:]  # Remove ```
        
        if text.endswith("```"):
            text = text[:-3]  # Remove trailing ```
        
        text = text.strip()
        
        # Try to find JSON object if there's extra text
        if not text.startswith('{'):
            # Look for first {
            start = text.find('{')
            if start != -1:
                text = text[start:]
            else:
                logger.warning(f"No JSON object found in response. Text: {text[:200]}")
                return self._default_response()
        
        try:
            data = json.loads(text)
            
            # Normalize structure to ensure consistency
            normalized = self._normalize_structure(data)
            return normalized
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON response: {e}")
            logger.debug(f"Raw output: {text[:500]}...")
            return self._default_response()
    
    def _normalize_structure(self, data: Dict) -> Dict:
        """
        Normalize JSON structure to ensure consistency.
        
        Args:
            data: Raw parsed JSON
            
        Returns:
            Normalized structure
        """
        # Ensure all required fields exist
        normalized = {
            "description": data.get("description", "No description available"),
            "people": data.get("people", {}),
            "scene": data.get("scene", {}),
            "camera": data.get("camera", {}),
            "mood": data.get("mood", "neutral")
        }
        
        # Normalize people structure
        if isinstance(normalized["people"], dict):
            normalized["people"] = {
                "count": normalized["people"].get("count", 0),
                "visible": normalized["people"].get("visible", False),
                "faces_visible": normalized["people"].get("faces_visible", 0),
                "actions": normalized["people"].get("actions", []),
                "expressions": normalized["people"].get("expressions", [])
            }
        
        # Ensure actions/expressions are lists
        if not isinstance(normalized["people"]["actions"], list):
            normalized["people"]["actions"] = []
        if not isinstance(normalized["people"]["expressions"], list):
            normalized["people"]["expressions"] = []
        
        return normalized
    
    def _default_response(self, frame_path: Optional[Path] = None) -> Dict:
        """
        Generate default response for failed analyses.
        
        Args:
            frame_path: Optional frame path
            
        Returns:
            Default analysis dict
        """
        return {
            "description": "Analysis unavailable for this frame.",
            "people": {
                "count": 0,
                "visible": False,
                "faces_visible": 0,
                "actions": [],
                "expressions": []
            },
            "scene": {
                "location_type": "unknown",
                "indoor_outdoor": "unknown",
                "lighting": "unknown",
                "time_of_day": "unknown",
                "description": "No scene description available"
            },
            "camera": {
                "shot_type": "unknown",
                "angle": "unknown",
                "movement": "unknown"
            },
            "mood": "neutral",
            "frame_path": frame_path.as_posix() if frame_path else "unknown",
            "model": "nvidia-llama-3.2-90b-vision",
            "status": "analysis_failed"
        }
    
    def analyze_batch(self, frame_paths: list, video_context: Optional[Dict] = None, progress_bar=None) -> list:
        """
        Analyze multiple frames sequentially (NVIDIA API doesn't support batching).
        
        Args:
            frame_paths: List of frame paths
            video_context: Optional video-level metadata
            progress_bar: Optional tqdm progress bar
            
        Returns:
            List of analysis dicts
        """
        results = []
        
        for i, frame_path in enumerate(frame_paths):
            # Build frame context
            frame_context = {
                "frame_number": i + 1,
                "total_frames": len(frame_paths)
            }
            
            # Analyze frame
            analysis = self.analyze_frame(frame_path, video_context, frame_context)
            results.append(analysis)
            
            if progress_bar:
                progress_bar.update(1)
        
        return results
