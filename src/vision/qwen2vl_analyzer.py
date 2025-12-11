"""Qwen2-VL-based visual analysis for rich scene understanding."""

import torch
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Union
from PIL import Image
from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info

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
  "objects": ["list all visible objects and items"],
  "people": {
    "count": number of people visible,
    "visible": true/false,
    "faces_visible": number of faces detected,
    "pose": "sitting/standing/walking/lying/bending/other",
    "actions": ["what people are doing"],
    "expressions": ["emotional expressions visible"],
    "looking_at": "camera/away/down/screen/object",
    "hands": "description of hand positions or gestures"
  },
  "scene": {
    "location_type": "bedroom/kitchen/office/outdoor/street/etc",
    "indoor_outdoor": "indoor/outdoor/unknown",
    "lighting": "natural/artificial/dim/bright",
    "time_of_day": "morning/afternoon/evening/night/unknown",
    "background": "brief description of background elements"
  },
  "activity": "one sentence describing the overall activity or action happening",
  "camera": {
    "shot_type": "close-up/medium-shot/wide-shot/extreme-close-up",
    "angle": "eye-level/high-angle/low-angle/dutch-angle",
    "movement": "static/panning/handheld-shake/zooming/tracking"
  },
  "mood": "overall emotional tone or atmosphere",
  "text_visible": ["any text visible on screen or in frame"],
  "quality_notes": "any notable quality issues like blur, overexposure, etc"
}

Respond ONLY with valid JSON, no additional text."""
    
    def analyze_frame(self, frame_path: Union[Path, str]) -> Dict:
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
                            "text": self.analysis_prompt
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
                    max_new_tokens=512,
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
    
    def analyze_batch(self, frame_paths: List[Union[Path, str]]) -> List[Dict]:
        """
        Analyze multiple frames sequentially.
        
        Note: Qwen2-VL doesn't support efficient batching like CLIP,
        so we process frames one at a time.
        
        Args:
            frame_paths: List of paths to frame images
            
        Returns:
            List of analysis dicts
        """
        results = []
        for frame_path in frame_paths:
            result = self.analyze_frame(frame_path)
            results.append(result)
        return results
    
    def _parse_json_response(self, text: str) -> Dict:
        """
        Parse JSON from model response.
        
        Args:
            text: Raw model output
            
        Returns:
            Parsed JSON dict or error dict
        """
        try:
            # Try to find JSON in response
            start_idx = text.find('{')
            end_idx = text.rfind('}') + 1
            
            if start_idx == -1 or end_idx == 0:
                logger.warning(f"No JSON found in response: {text[:100]}")
                return self._get_default_response()
            
            json_str = text[start_idx:end_idx]
            analysis = json.loads(json_str)
            
            # Validate required fields
            if not isinstance(analysis, dict):
                logger.warning("Response is not a dict")
                return self._get_default_response()
            
            return analysis
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}")
            logger.debug(f"Raw response: {text}")
            return self._get_default_response()
    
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
