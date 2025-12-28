"""
Step 4e: Digest Creator - Extract lightweight metadata for LLM classification.

Converts 107KB final_metadata files into 1-2KB digest files optimized for LLM context.
Removes per-frame technical data, keeps only essential classification information.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.console import Console

from config import PipelineConfig

logger = logging.getLogger(__name__)


class Step4eDigestCreator:
    """Create lightweight video digests from final metadata for efficient LLM classification."""
    
    def __init__(self, config: PipelineConfig):
        """
        Initialize digest creator.
        
        Args:
            config: Pipeline configuration
        """
        self.config = config
        self.input_folder = config.output_folder / "final_metadata"
        self.output_folder = config.output_folder / "digest_metadata"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        self.console = Console()
    
    def process(self) -> Dict[str, Any]:
        """
        Process all final_metadata files and create digests.
        
        Returns:
            Summary statistics
        """
        logger.info("=" * 60)
        logger.info("STEP 4E: DIGEST CREATION")
        logger.info("=" * 60)
        
        if not self.input_folder.exists():
            logger.error(f"Final metadata folder not found: {self.input_folder}")
            self.console.print(f"[red]✗[/red] No final_metadata folder found. Run Step 4 first.")
            return None
        
        # Find all merged metadata files
        metadata_files = list(self.input_folder.glob("*_merged.json"))
        
        if not metadata_files:
            logger.error("No merged metadata files found")
            self.console.print(f"[red]✗[/red] No merged metadata files found")
            return None
        
        self.console.print(f"[cyan]Found {len(metadata_files)} videos to process[/cyan]")
        
        # Process each file
        stats = {
            "total": len(metadata_files),
            "successful": 0,
            "failed": 0,
            "total_input_size": 0,
            "total_output_size": 0
        }
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=self.console
        ) as progress:
            task = progress.add_task("[cyan]Creating digests...", total=len(metadata_files))
            
            for metadata_file in metadata_files:
                try:
                    # Load full metadata
                    with open(metadata_file, 'r', encoding='utf-8') as f:
                        full_metadata = json.load(f)
                    
                    input_size = metadata_file.stat().st_size
                    stats["total_input_size"] += input_size
                    
                    # Create digest
                    digest = self._create_digest(full_metadata)
                    
                    # Save digest
                    video_id = full_metadata.get('video_id', metadata_file.stem.replace('_merged', ''))
                    output_file = self.output_folder / f"{video_id}_digest.json"
                    
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(digest, f, indent=2, ensure_ascii=False)
                    
                    output_size = output_file.stat().st_size
                    stats["total_output_size"] += output_size
                    stats["successful"] += 1
                    
                    logger.debug(f"Created digest for {video_id}: {input_size} → {output_size} bytes ({100 - output_size/input_size*100:.1f}% reduction)")
                    
                except Exception as e:
                    logger.error(f"Failed to create digest for {metadata_file.name}: {e}")
                    stats["failed"] += 1
                
                progress.update(task, advance=1)
        
        # Calculate compression ratio
        compression_ratio = (1 - stats["total_output_size"] / stats["total_input_size"]) * 100
        
        self.console.print(f"[green]✓[/green] Created {stats['successful']} digests")
        self.console.print(f"  Input size: {stats['total_input_size'] / 1024:.1f} KB")
        self.console.print(f"  Output size: {stats['total_output_size'] / 1024:.1f} KB")
        self.console.print(f"  Compression: {compression_ratio:.1f}%")
        
        if stats["failed"] > 0:
            self.console.print(f"[yellow]⚠[/yellow] {stats['failed']} files failed")
        
        return stats
    
    def _create_digest(self, full_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract essential information from full metadata.
        
        Args:
            full_metadata: Complete metadata from Step 4
            
        Returns:
            Lightweight digest optimized for LLM classification
        """
        # Extract speech quotes (first 8 dialogue segments)
        speech_quotes = []
        if full_metadata.get('full_transcription'):
            segments = full_metadata['full_transcription'].get('segments', [])
            for seg in segments[:8]:  # Limit to first 8 quotes
                text = seg.get('text', '').strip()
                if text and len(text) > 5:  # Skip very short segments
                    speech_quotes.append(text)
        
        has_speech = len(speech_quotes) > 0
        
        # Aggregate visual descriptions from timeline
        visual_descriptions = []
        locations = set()
        activities = set()
        person_visible = False
        looking_at_camera = False
        
        timeline = full_metadata.get('timeline', [])
        for entry in timeline:
            visual = entry.get('visual', {})
            
            # Collect descriptions
            desc = visual.get('description', '')
            if desc and 'unable to analyze' not in desc.lower():
                visual_descriptions.append(desc)
            
            # Extract location hints
            scene = visual.get('scene', {})
            if scene.get('location_type') and scene['location_type'] != 'unknown':
                locations.add(scene['location_type'])
            if scene.get('indoor_outdoor') and scene['indoor_outdoor'] != 'unknown':
                locations.add(scene['indoor_outdoor'])
            
            # Extract activities
            activity = visual.get('activity', '')
            if activity:
                activities.add(activity)
            
            # Person detection
            people = visual.get('people', {})
            if people.get('visible'):
                person_visible = True
            if people.get('looking_at') == 'camera':
                looking_at_camera = True
        
        # Create aggregated visual description (use first 3 unique descriptions)
        unique_descriptions = []
        seen = set()
        for desc in visual_descriptions:
            # Simple deduplication
            key = desc[:50].lower()
            if key not in seen:
                unique_descriptions.append(desc)
                seen.add(key)
                if len(unique_descriptions) >= 3:
                    break
        
        primary_description = " ".join(unique_descriptions) if unique_descriptions else "No visual description available"
        
        # Determine shot type (from first keyframe with valid data)
        shot_type = "unknown"
        for entry in timeline:
            st = entry.get('visual', {}).get('shot_type')
            if st and st != 'unknown':
                shot_type = st
                break
        
        # Get resolution and quality
        metadata = full_metadata.get('metadata', {})
        resolution = f"{metadata.get('width', 0)}x{metadata.get('height', 0)}"
        
        # Calculate overall quality from technical data
        blur_scores = []
        edge_scores = []
        for entry in timeline:
            tech = entry.get('visual', {}).get('technical', {})
            if tech.get('blur_score') is not None:
                blur_scores.append(tech['blur_score'])
            if tech.get('edge_density') is not None:
                edge_scores.append(tech['edge_density'])
        
        avg_blur = sum(blur_scores) / len(blur_scores) if blur_scores else 50
        avg_edge = sum(edge_scores) / len(edge_scores) if edge_scores else 0.01
        
        # Classify quality
        if avg_blur < 30 and avg_edge > 0.02:
            quality = "high"
        elif avg_blur < 50 and avg_edge > 0.01:
            quality = "medium"
        else:
            quality = "low"
        
        # Build digest
        digest = {
            "video_id": full_metadata.get('video_id', ''),
            "duration_seconds": metadata.get('duration', 0),
            
            "speech": {
                "has_speech": has_speech,
                "quotes": speech_quotes,
                "language": full_metadata.get('language', 'unknown')
            },
            
            "visual": {
                "primary_description": primary_description[:500],  # Limit length
                "location": sorted(list(locations)),
                "activities": sorted(list(activities)),
                "person_visible": person_visible,
                "looking_at_camera": looking_at_camera,
                "shot_type": shot_type
            },
            
            "technical": {
                "resolution": resolution,
                "overall_quality": quality,
                "avg_blur_score": round(avg_blur, 1),
                "avg_edge_density": round(avg_edge, 4)
            },
            
            "_meta": {
                "source_file": str(full_metadata.get('video_path', '')),
                "processing_step": "4e_digest",
                "timeline_frames": len(timeline),
                "speech_segments": len(speech_quotes)
            }
        }
        
        return digest


def main():
    """Standalone execution for testing."""
    import sys
    from config import PipelineConfig
    
    if len(sys.argv) < 2:
        print("Usage: python step4e_digest_creator.py <input_folder>")
        sys.exit(1)
    
    input_folder = Path(sys.argv[1])
    config = PipelineConfig(
        input_folder=input_folder,
        output_folder=input_folder / ".AiEditor"
    )
    
    creator = Step4eDigestCreator(config)
    result = creator.process()
    
    if result:
        print(f"\n✓ Successfully created {result['successful']} digests")
        print(f"  Compression: {(1 - result['total_output_size'] / result['total_input_size']) * 100:.1f}%")


if __name__ == "__main__":
    main()
