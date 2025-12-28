"""Qwen2-VL-based visual analysis for rich scene understanding."""

import os
import torch
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Union
from PIL import Image
# Disable torchvision NMS registration when the backend kernel is missing (CPU-only builds)
os.environ.setdefault("TORCHVISION_DISABLE_NMS_BACKEND", "1")

from transformers import Qwen2VLForConditionalGeneration, AutoProcessor, BitsAndBytesConfig
from qwen_vl_utils import process_vision_info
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
        confidence_threshold: float = 0.7,
        use_quantization: bool = True
    ):
        """
        Initialize Qwen2-VL analyzer.
        
        Args:
            model_name: HuggingFace model ID (default: 2B instruct model)
            device: 'cuda' or 'cpu'
            confidence_threshold: Minimum confidence for detections (not used currently)
            use_quantization: Use 4-bit quantization to reduce memory (recommended)
        """
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError(
                "CUDA requested but no compatible GPU detected. Use --device cpu if you want a CPU run."
            )

        self.device = "cuda" if device == "cuda" else "cpu"
        
        logger.info(f"Loading Qwen2-VL model: {model_name} on {self.device}")
        if use_quantization and self.device == "cuda":
            logger.info("Using 4-bit quantization (reduces memory by ~75%)")
        
        # Load model and processor
        if self.device == "cuda":
            if use_quantization:
                # 4-bit quantization: Reduces memory from ~8GB to ~2GB
                quantization_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_quant_type="nf4"
                )
                
                self.model = Qwen2VLForConditionalGeneration.from_pretrained(
                    model_name,
                    quantization_config=quantization_config,
                    device_map="auto",
                    low_cpu_mem_usage=True
                )
            else:
                # For GPU: Use device_map for efficient memory management
                self.model = Qwen2VLForConditionalGeneration.from_pretrained(
                    model_name,
                    torch_dtype=torch.float16,
                    device_map="auto"
                )
        else:
            # For CPU: Load normally
            self.model = Qwen2VLForConditionalGeneration.from_pretrained(
                model_name,
                torch_dtype=torch.float32
            )
        
        self.processor = AutoProcessor.from_pretrained(model_name)
        
        if self.device == "cpu":
            self.model = self.model.to("cpu")
        
        self.model.eval()
        logger.info(f"Qwen2-VL loaded successfully on {self.device}")
        
        # Analysis prompt template
        self.analysis_prompt = """Analyze this video frame and provide a detailed JSON response with the following structure:
{
  "description": "2 sentence detailed description of what's happening in this frame. Include context about the scene, people's actions, objects, and overall atmosphere. and what is happening.",
  "people": {
    "count": 0,
    "visible": false,
    "faces_visible": 0,
    "actions": ["action1", "action2"],
    "expressions": ["expression1", "expression2"] 
  },
  "scene": {
    "location_type": "bedroom/office/street/etc",
    "indoor_outdoor": "indoor/outdoor",
    "lighting": "natural/artificial/dim",
    "time_of_day": "day/night/unknown",
    "description": "detailed description of background, objects, environment"
  },
  "camera": {
    "shot_type": "close-up/medium-shot/wide-shot",
    "angle": "eye-level/high-angle/low-angle",
    "movement": "static/panning/handheld"
  },
  "mood": "emotional tone" 
}

STRICT RULES:
1. description = 2-3 sentences with rich narrative detail (MOST IMPORTANT)
2. people = single object (NOT array)
3. actions/expressions = arrays of strings
4. scene.description = detailed environment/objects/background description
5. NO markdown code blocks
6. NO explanations outside JSON
7. Start with { end with }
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
        import time
        timings = {}
        t_start = time.time()
        
        try:
            frame_path = Path(frame_path)
            
            # Load and resize image for faster VLM processing
            # Vision encoders work well with smaller images (336p is optimal for most VLMs)
            t_img_start = time.time()
            image = Image.open(frame_path).convert("RGB")
            
            # Resize to max 336px on shortest side (maintains aspect ratio)
            width, height = image.size
            if min(width, height) > 336:
                scale = 336 / min(width, height)
                new_width = int(width * scale)
                new_height = int(height * scale)
                image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            timings['image_load_resize'] = time.time() - t_img_start
            
            # Build prompt with context
            t_prompt = time.time()
            prompt = self.build_prompt(video_context, frame_context)
            timings['prompt_build'] = time.time() - t_prompt
            
            # Prepare message for Qwen2-VL (use PIL image directly instead of file path)
            t_prep = time.time()
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "image": image  # Use resized PIL image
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
            timings['tokenization'] = time.time() - t_prep
            
            # Move to device
            t_device = time.time()
            inputs = inputs.to(self.device)
            timings['device_transfer'] = time.time() - t_device
            
            # Generate analysis
            t_gen = time.time()
            with torch.no_grad():
                generated_ids = self.model.generate(
                    **inputs,
                    max_new_tokens=256,  # Enough for complete JSON with 2-3 sentence descriptions
                    do_sample=False,  # Greedy decoding for consistent JSON structure
                    use_cache=True  # Enable KV cache for faster generation
                )
            timings['generation'] = time.time() - t_gen
            
            # Decode output
            t_decode = time.time()
            generated_ids_trimmed = [
                out_ids[len(in_ids):] 
                for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
            ]
            
            output_text = self.processor.batch_decode(
                generated_ids_trimmed,
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False
            )[0]
            timings['decoding'] = time.time() - t_decode
            
            # Parse JSON response
            t_parse = time.time()
            analysis = self._parse_json_response(output_text)
            timings['json_parse'] = time.time() - t_parse
            
            # Add metadata
            analysis["frame_path"] = frame_path.as_posix()
            analysis["model"] = "qwen2-vl"
            
            timings['total'] = time.time() - t_start
            
            # Log detailed timing breakdown
            logger.debug(
                f"Frame analysis timing: "
                f"img={timings['image_load_resize']:.3f}s, "
                f"prompt={timings['prompt_build']:.3f}s, "
                f"token={timings['tokenization']:.3f}s, "
                f"device={timings['device_transfer']:.3f}s, "
                f"gen={timings['generation']:.3f}s, "
                f"decode={timings['decoding']:.3f}s, "
                f"parse={timings['json_parse']:.3f}s, "
                f"TOTAL={timings['total']:.3f}s"
            )
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing frame {frame_path}: {e}")
            return self._get_error_response(frame_path, str(e))
    
    def analyze_batch(self, frame_paths: List[Union[Path, str]], max_workers: int = 1, 
                     video_context: Optional[Dict] = None, frame_contexts: Optional[List[Dict]] = None) -> List[Dict]:
        """
        Analyze multiple frames sequentially with progress bar.
        
        Args:
            frame_paths: List of paths to frame images
            max_workers: Ignored (kept for backward compatibility)
            video_context: Optional dict with video-level info (duration, resolution, etc.)
            frame_contexts: Optional list of dicts with per-frame info (frame_number, timestamp, etc.)
            
        Returns:
            List of analysis dicts in original order
        """
        total = len(frame_paths)
        logger.info(f"Analyzing {total} frames sequentially...")
        
        # Process frames sequentially
        results = []
        
        with tqdm(total=total, desc="VLM Analysis", unit="frame") as pbar:
            for idx, frame_path in enumerate(frame_paths):
                try:
                    # Get frame-specific context if provided
                    frame_ctx = frame_contexts[idx] if frame_contexts and idx < len(frame_contexts) else None
                    result = self.analyze_frame(frame_path, video_context, frame_ctx)
                    results.append(result)
                except Exception as e:
                    logger.error(f"Error processing frame {idx}: {e}")
                    results.append(self._get_error_response(frame_path, str(e)))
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
        # Ensure text_content is properly structured dict
        if "text_content" in response:
            if not isinstance(response["text_content"], dict):
                response["text_content"] = {"banner": "", "signs": "", "labels": "", "other": ""}
            else:
                # Ensure all expected keys exist
                for key in ["banner", "signs", "labels", "other"]:
                    if key not in response["text_content"]:
                        response["text_content"][key] = ""
        else:
            # Add default text_content if missing
            response["text_content"] = {"banner": "", "signs": "", "labels": "", "other": ""}
        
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
            "description": "Unable to analyze this frame due to an error.",
            "people": {
                "count": 0,
                "visible": False,
                "faces_visible": 0,
                "actions": [],
                "expressions": [],
                "looking_at": "unknown"
            },
            "scene": {
                "location_type": "unknown",
                "indoor_outdoor": "unknown",
                "lighting": "unknown",
                "time_of_day": "unknown",
                "description": "unable to analyze"
            },
            "camera": {
                "shot_type": "unknown",
                "angle": "unknown",
                "movement": "unknown"
            },
            "mood": "unknown",
            "text_content": {
                "banner": "",
                "signs": "",
                "labels": "",
                "other": ""
            }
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
