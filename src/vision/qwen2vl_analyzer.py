"""Qwen2-VL-based visual analysis for rich scene understanding."""

import torch
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Union
from PIL import Image
from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

logger = logging.getLogger(__name__)


class Qwen2VLAnalyzer:
    """
    Qwen2-VL vision-language model for comprehensive scene analysis.
    Replaces CLIP with much deeper understanding of visual content.
    """
    
    def __init__(
        self,
        model_name: str = "Qwen/Qwen2-VL-2B-Instruct",
        device: str = "cuda",
        confidence_threshold: float = 0.7
    ):
        """
        Initialize Qwen2-VL analyzer.
        
        Args:
            model_name: HuggingFace model ID (default: 2B instruct model)
            device: 'cuda' or 'cpu'
            confidence_threshold: Minimum confidence for detections (not used currently)
        """
        self.device = device if torch.cuda.is_available() else "cpu"
        if self.device == "cpu" and device == "cuda":
            logger.warning("CUDA requested but not available, falling back to CPU")
        
        logger.info(f"Loading Qwen2-VL model: {model_name} on {self.device}")
        
        # Load model and processor
        self.model = Qwen2VLForConditionalGeneration.from_pretrained(
            model_name,
            torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
            device_map="auto" if self.device == "cuda" else None
        )
        
        self.processor = AutoProcessor.from_pretrained(model_name)
        
        if self.device == "cpu":
            self.model = self.model.to("cpu")
        
        self.model.eval()
        logger.info(f"Qwen2-VL loaded successfully on {self.device}")
        
        # Analysis prompt template
        self.analysis_prompt = """Analyze this video frame and provide a detailed JSON response with the following structure:
{
  "description": "2-3 sentence detailed description of what's happening in this frame. Include context about the scene, people's actions, objects, and overall atmosphere.",
  "objects": ["list", "all", "visible", "objects"],
  "people": {
    "count": 0,
    "visible": false,
    "faces_visible": 0,
    "pose": "sitting/standing/walking",
    "actions": ["action1", "action2"],
    "expressions": ["expression1", "expression2"],
    "looking_at": "camera/away/down",
    "hands": "visible/hidden/gesture"
  },
  "scene": {
    "location_type": "bedroom/office/street/etc",
    "indoor_outdoor": "indoor/outdoor",
    "lighting": "natural/artificial/dim",
    "time_of_day": "day/night/unknown",
    "background": "brief description"
  },
  "activity": "concise summary of main action",
  "camera": {
    "shot_type": "close-up/medium-shot/wide-shot",
    "angle": "eye-level/high-angle/low-angle",
    "movement": "static/panning/handheld"
  },
  "mood": "emotional tone",
  "text_visible": ["text1", "text2"],
  "quality_notes": "blur/overexposure or empty"
}

STRICT RULES:
1. description = 2-3 sentences with rich narrative detail (MOST IMPORTANT)
2. objects = array of strings ONLY (NOT objects/dicts)
3. people = single object (NOT array)
4. actions/expressions = arrays of strings
5. text_visible = array (NOT boolean)
6. NO markdown code blocks
7. NO explanations outside JSON
8. Start with { end with }
"""
    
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
        Analyze a single video frame with Qwen2-VL.
        
        Args:
            frame_path: Path to frame image file
            
        Returns:
            Dict with comprehensive scene analysis
        """
        try:
            frame_path = Path(frame_path)
            
            # Load image
            image = Image.open(frame_path).convert("RGB")
            
            # Build prompt with context
            prompt = self.build_prompt(video_context, frame_context)
            
            # Prepare message for Qwen2-VL
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "image": frame_path.as_posix()
                        },
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ]
                }
            ]
            
            # Process inputs
            text = self.processor.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            
            image_inputs, video_inputs = process_vision_info(messages)
            
            inputs = self.processor(
                text=[text],
                images=image_inputs,
                videos=video_inputs,
                padding=True,
                return_tensors="pt"
            )
            
            # Move to device
            inputs = inputs.to(self.device)
            
            # Generate analysis
            with torch.no_grad():
                generated_ids = self.model.generate(
                    **inputs,
                    max_new_tokens=256,  # Reduced for faster generation
                    temperature=0.1,  # Low temperature for more consistent JSON
                    do_sample=False
                )
            
            # Decode output
            generated_ids_trimmed = [
                out_ids[len(in_ids):] 
                for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
            ]
            
            output_text = self.processor.batch_decode(
                generated_ids_trimmed,
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False
            )[0]
            
            # Parse JSON response
            analysis = self._parse_json_response(output_text)
            
            # Add metadata
            analysis["frame_path"] = frame_path.as_posix()
            analysis["model"] = "qwen2-vl"
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing frame {frame_path}: {e}")
            return self._get_error_response(frame_path, str(e))
    
    def analyze_batch(self, frame_paths: List[Union[Path, str]], max_workers: int = 2, 
                     video_context: Optional[Dict] = None, frame_contexts: Optional[List[Dict]] = None) -> List[Dict]:
        """
        Analyze multiple frames with parallel processing and progress bar.
        
        Uses ThreadPoolExecutor for parallel GPU inference (2-4 workers recommended).
        More workers = faster but higher GPU memory usage.
        
        Args:
            frame_paths: List of paths to frame images
            max_workers: Number of parallel workers (default: 2)
            video_context: Optional dict with video-level info (duration, resolution, etc.)
            frame_contexts: Optional list of dicts with per-frame info (frame_number, timestamp, etc.)
            
        Returns:
            List of analysis dicts in original order
        """
        total = len(frame_paths)
        logger.info(f"Analyzing {total} frames with {max_workers} parallel workers...")
        
        # Use ThreadPoolExecutor for parallel processing
        results = [None] * total  # Pre-allocate to maintain order
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks with context
            future_to_idx = {}
            for idx, frame_path in enumerate(frame_paths):
                # Get frame-specific context if provided
                frame_ctx = frame_contexts[idx] if frame_contexts and idx < len(frame_contexts) else None
                future = executor.submit(self.analyze_frame, frame_path, video_context, frame_ctx)
                future_to_idx[future] = idx
            
            # Process results with progress bar
            with tqdm(total=total, desc="VLM Analysis", unit="frame") as pbar:
                for future in as_completed(future_to_idx):
                    idx = future_to_idx[future]
                    try:
                        results[idx] = future.result()
                    except Exception as e:
                        logger.error(f"Error processing frame {idx}: {e}")
                        results[idx] = self._get_error_response(frame_paths[idx], str(e))
                    pbar.update(1)
        
        return results
    
    def _parse_json_response(self, text: str) -> Dict:
        """
        Parse JSON from model response.
        Handles markdown code blocks and raw JSON.
        
        Args:
            text: Raw model output
            
        Returns:
            Parsed JSON dict or error dict
        """
        try:
            # Remove markdown code blocks if present
            if '```json' in text:
                # Extract content between ```json and ```
                start_marker = '```json'
                end_marker = '```'
                start_idx = text.find(start_marker)
                if start_idx != -1:
                    start_idx += len(start_marker)
                    end_idx = text.find(end_marker, start_idx)
                    if end_idx != -1:
                        text = text[start_idx:end_idx].strip()
            elif '```' in text:
                # Handle ``` without json specifier
                parts = text.split('```')
                if len(parts) >= 2:
                    text = parts[1].strip()
            
            # Try to find JSON object in remaining text
            start_idx = text.find('{')
            end_idx = text.rfind('}') + 1
            
            if start_idx == -1 or end_idx == 0:
                logger.warning(f"No JSON found in response: {text[:100]}")
                return self._get_default_response()
            
            json_str = text[start_idx:end_idx]
            analysis = json.loads(json_str)
            
            # Validate and normalize structure
            if not isinstance(analysis, dict):
                logger.warning("Response is not a dict")
                return self._get_default_response()
            
            # Normalize structure
            analysis = self._normalize_response(analysis)
            
            return analysis
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}")
            logger.debug(f"Raw response: {text[:200]}")
            return self._get_default_response()
    
    def _normalize_response(self, response: Dict) -> Dict:
        """
        Normalize VLM response to ensure consistent structure.
        Fixes common issues like wrong field types.
        """
        # Ensure objects is array of strings
        if "objects" in response:
            if isinstance(response["objects"], list):
                # Filter out non-string items (sometimes VLM puts dicts here)
                response["objects"] = [
                    obj if isinstance(obj, str) else str(obj.get("name", "unknown"))
                    for obj in response["objects"]
                ]
            else:
                response["objects"] = []
        
        # Ensure text_visible is array
        if "text_visible" in response:
            if isinstance(response["text_visible"], bool):
                response["text_visible"] = []
            elif not isinstance(response["text_visible"], list):
                response["text_visible"] = []
        
        # Ensure people is dict
        if "people" not in response or not isinstance(response["people"], dict):
            response["people"] = self._get_default_response()["people"]
        
        # Normalize people.actions and people.expressions to arrays
        if "actions" in response["people"]:
            if isinstance(response["people"]["actions"], str):
                response["people"]["actions"] = [response["people"]["actions"]]
            elif not isinstance(response["people"]["actions"], list):
                response["people"]["actions"] = []
        
        if "expressions" in response["people"]:
            if isinstance(response["people"]["expressions"], str):
                response["people"]["expressions"] = [response["people"]["expressions"]]
            elif not isinstance(response["people"]["expressions"], list):
                response["people"]["expressions"] = []
        
        return response
    
    def _get_default_response(self) -> Dict:
        """Return default response structure when parsing fails."""
        return {
            "objects": [],
            "people": {
                "count": 0,
                "visible": False,
                "faces_visible": 0,
                "pose": "unknown",
                "actions": [],
                "expressions": [],
                "looking_at": "unknown",
                "hands": "unknown"
            },
            "scene": {
                "location_type": "unknown",
                "indoor_outdoor": "unknown",
                "lighting": "unknown",
                "time_of_day": "unknown",
                "background": "unable to analyze"
            },
            "activity": "unable to determine",
            "camera": {
                "shot_type": "unknown",
                "angle": "unknown",
                "movement": "unknown"
            },
            "mood": "unknown",
            "text_visible": [],
            "quality_notes": "analysis failed"
        }
    
    def _get_error_response(self, frame_path: Path, error_msg: str) -> Dict:
        """Return error response structure."""
        response = self._get_default_response()
        response["frame_path"] = frame_path.as_posix()
        response["error"] = error_msg
        response["model"] = "qwen2-vl"
        return response
    
    def cleanup(self):
        """Free GPU memory."""
        if hasattr(self, 'model'):
            del self.model
        if hasattr(self, 'processor'):
            del self.processor
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Qwen2-VL model cleaned up")
