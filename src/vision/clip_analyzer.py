"""CLIP-based visual analysis for semantic tagging."""

import torch
import clip
from PIL import Image
from pathlib import Path
from typing import List, Dict, Optional
from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)


class VisionProvider(ABC):
    """Abstract base class for vision analysis providers."""
    
    @abstractmethod
    def analyze_frame(self, frame_path: Path) -> Dict:
        """
        Analyze a single frame.
        
        Returns:
            Dict with 'tags' and 'embedding' keys
        """
        pass
    
    @abstractmethod
    def analyze_batch(self, frame_paths: List[Path]) -> List[Dict]:
        """Analyze multiple frames in batch."""
        pass


class CLIPAnalyzer(VisionProvider):
    """CLIP-based vision analyzer with comprehensive semantic tagging."""
    
    def __init__(
        self,
        categories: Dict[str, List[str]],
        confidence_threshold: float = 0.23,
        device: str = "cpu",
        model_name: str = "ViT-B/32"
    ):
        """
        Initialize CLIP analyzer.
        
        Args:
            categories: Dict of category groups and their labels
            confidence_threshold: Minimum confidence to include tag
            device: 'cuda' or 'cpu'
            model_name: CLIP model variant
        """
        self.categories = categories
        self.confidence_threshold = confidence_threshold
        self.device = device
        
        logger.info(f"Loading CLIP model {model_name} on {device}...")
        self.model, self.preprocess = clip.load(model_name, device=device)
        
        # Flatten categories for processing
        self.all_labels = []
        for group_labels in categories.values():
            self.all_labels.extend(group_labels)
        
        logger.info(f"CLIP loaded with {len(self.all_labels)} semantic categories")
    
    def analyze_frame(self, frame_path: Path) -> Dict:
        """
        Analyze single frame with CLIP.
        
        Args:
            frame_path: Path to frame image
            
        Returns:
            Dict with:
                - tags: List[{label, confidence, category}]
                - embedding: 512-dim vector
                - top_category: Most confident category
        """
        try:
            # Load and preprocess image
            image = Image.open(frame_path).convert('RGB')
            image_input = self.preprocess(image).unsqueeze(0).to(self.device)
            
            # Encode image
            with torch.no_grad():
                image_features = self.model.encode_image(image_input)
                image_features /= image_features.norm(dim=-1, keepdim=True)
            
            # Encode text prompts
            text_prompts = [f"a photo of {label}" for label in self.all_labels]
            text_tokens = clip.tokenize(text_prompts).to(self.device)
            
            with torch.no_grad():
                text_features = self.model.encode_text(text_tokens)
                text_features /= text_features.norm(dim=-1, keepdim=True)
            
            # Calculate similarities
            similarities = (image_features @ text_features.T).squeeze(0)
            
            # Filter by threshold and organize
            tags = []
            for label, similarity in zip(self.all_labels, similarities):
                confidence = float(similarity)  # Convert to Python float
                if confidence >= self.confidence_threshold:
                    # Find which category this label belongs to
                    category = self._find_category(label)
                    tags.append({
                        "label": label,
                        "confidence": confidence,
                        "category": category
                    })
            
            # Sort by confidence
            tags.sort(key=lambda x: x["confidence"], reverse=True)
            
            # Get embedding as list (ensure native Python types)
            embedding = image_features.cpu().numpy().flatten().tolist()
            
            # Determine top category
            top_category = tags[0]["category"] if tags else "unknown"
            
            return {
                "tags": tags,
                "embedding": embedding,
                "top_category": top_category,
                "total_tags": len(tags)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing frame {frame_path}: {e}")
            return {
                "tags": [],
                "embedding": [],
                "top_category": "error",
                "total_tags": 0,
                "error": str(e)
            }
    
    def analyze_batch(self, frame_paths: List[Path], batch_size: int = 8) -> List[Dict]:
        """
        Analyze multiple frames in batches for efficiency.
        
        Args:
            frame_paths: List of frame paths
            batch_size: Number of frames to process at once
            
        Returns:
            List of analysis results
        """
        results = []
        total_batches = (len(frame_paths) + batch_size - 1) // batch_size
        
        for i in range(0, len(frame_paths), batch_size):
            batch = frame_paths[i:i + batch_size]
            batch_num = i // batch_size + 1
            
            logger.info(f"  → Analyzing batch {batch_num}/{total_batches} ({len(batch)} frames)...")
            
            for idx, frame_path in enumerate(batch):
                frame_num = i + idx + 1
                logger.info(f"    Frame {frame_num}/{len(frame_paths)}: {frame_path.name}")
                result = self.analyze_frame(frame_path)
                results.append(result)
        
        return results
    
    def _find_category(self, label: str) -> str:
        """Find which category group a label belongs to."""
        for category_name, labels in self.categories.items():
            if label in labels:
                return category_name
        return "other"
    
    def generate_scene_description(self, tags: List[Dict], max_tags: int = 5) -> str:
        """
        Generate natural language scene description from tags.
        
        Args:
            tags: List of tag dicts with label and confidence
            max_tags: Maximum tags to include
            
        Returns:
            Natural language description
        """
        if not tags:
            return "No clear scene detected"
        
        # Get top tags
        top_tags = tags[:max_tags]
        labels = [tag["label"] for tag in top_tags]
        
        # Build description
        if len(labels) == 1:
            return labels[0]
        elif len(labels) == 2:
            return f"{labels[0]} and {labels[1]}"
        else:
            return ", ".join(labels[:-1]) + f", and {labels[-1]}"
    
    def determine_shot_type(self, tags: List[Dict]) -> str:
        """Determine shot type from tags."""
        shot_types = [
            "close-up shot", "extreme close-up", "medium shot",
            "medium close-up", "wide shot", "extreme wide shot"
        ]
        
        for tag in tags:
            if tag["label"] in shot_types:
                return tag["label"]
        
        return "medium shot"  # Default
    
    def check_person_visible(self, tags: List[Dict]) -> bool:
        """Check if a person is visible in the frame."""
        person_labels = ["person visible", "multiple people", "person facing camera"]
        
        for tag in tags:
            if tag["label"] in person_labels:
                return True
        
        return False
    
    def check_speaker_visible(self, tags: List[Dict]) -> bool:
        """Check if person appears to be speaking."""
        speaking_labels = ["speaking to camera", "talking", "person facing camera"]
        
        for tag in tags:
            if tag["label"] in speaking_labels and tag["confidence"] > 0.3:
                return True
        
        return False
