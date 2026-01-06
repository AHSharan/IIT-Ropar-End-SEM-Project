"""
Step 5a: Video Sequencer V2 - Two-Phase Batched LLM Classification

Phase 1: Batch Classification (3 parallel calls of 10 videos each)
    - Each batch classifies videos into scenes independently
    - Uses digest_metadata (1.2KB per video) instead of llm_summaries

Phase 2: Global Refinement (1 call with all classifications)
    - Reviews all batch results for cross-batch inconsistencies
    - Fixes misclassified videos that belong in earlier/later batches
    - Ensures balanced scene distribution

Phase 3: Scene Ordering (4 calls, one per scene)
    - Orders videos within each scene based on narrative flow
    - Each scene call only sees its own videos (small context)
    - Generates final EDL with correct timing
"""

import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

from openai import OpenAI
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.console import Console
from rich.table import Table

from config import PipelineConfig

logger = logging.getLogger(__name__)


class Step5aVideoSequencerV2:
    """Two-phase batched video sequencing with digest metadata."""
    
    # Default NVIDIA API settings
    DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
    DEFAULT_MODEL = "deepseek-ai/deepseek-r1"
    DEFAULT_API_KEY = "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"
    
    # Batch configuration
    BATCH_SIZE = 10
    
    def __init__(
        self,
        config: PipelineConfig,
        api_key: Optional[str] = None,
        model: Optional[str] = None
    ):
        """
        Initialize the two-phase video sequencer.
        
        Args:
            config: Pipeline configuration
            api_key: NVIDIA API key (optional, uses default if not provided)
            model: LLM model to use (default: deepseek-ai/deepseek-r1)
        """
        self.config = config
        
        # API configuration
        self.api_key = api_key or os.getenv("NVIDIA_API_KEY") or self.DEFAULT_API_KEY
        self.model = model or self.DEFAULT_MODEL
        self.base_url = self.DEFAULT_BASE_URL
        
        # Output folder
        self.output_folder = config.output_folder / "edl"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize Rich console
        self.console = Console()
        
        self.console.print(f"[cyan]Initializing Two-Phase Video Sequencer (Step 5a V2)...[/cyan]")
        self.console.print(f"  Model: [yellow]{self.model}[/yellow]")
        self.console.print(f"  Batch Size: [yellow]{self.BATCH_SIZE} videos[/yellow]")
        
        # Initialize OpenAI-compatible client
        try:
            self.client = OpenAI(
                base_url=self.base_url,
                api_key=self.api_key
            )
            self.console.print(f"[green]✓[/green] OpenAI client initialized")
        except Exception as e:
            self.console.print(f"[red]✗[/red] Failed to initialize OpenAI client: {e}")
            logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
        
        logger.info(f"Step 5a Video Sequencer V2 initialized")
        logger.info(f"  Model: {self.model}")
        logger.info(f"  Output: {self.output_folder}")
    
    def process(self) -> Dict[str, Any]:
        """
        Generate Edit Decision List (EDL) using two-phase approach.
        
        Returns:
            EDL data structure
        """
        logger.info("=" * 60)
        logger.info("STEP 5A V2: TWO-PHASE VIDEO SEQUENCING")
        logger.info("=" * 60)
        
        # Load script
        script_data = self._load_script()
        if script_data:
            self.console.print(f"[green]✓[/green] Script loaded: {len(script_data.get('condensed_text', ''))} chars")
        else:
            self.console.print(f"[yellow]⚠[/yellow] No script - will sequence based on video content only")
        
        # Load digest metadata
        digests = self._load_digests()
        if not digests:
            logger.error("No digest metadata found. Run Step 4e first.")
            return None
        
        self.console.print(f"[cyan]Loaded {len(digests)} video digests[/cyan]")
        
        # Phase 1: Batch Classification
        self.console.print("\n[bold cyan]═══ PHASE 1: BATCH CLASSIFICATION ═══[/bold cyan]")
        batch_results = self._phase1_batch_classification(script_data, digests)
        
        # Phase 2: Global Refinement
        self.console.print("\n[bold cyan]═══ PHASE 2: GLOBAL REFINEMENT ═══[/bold cyan]")
        refined_classifications = self._phase2_global_refinement(script_data, batch_results, digests)
        
        # Phase 3: Scene Ordering
        self.console.print("\n[bold cyan]═══ PHASE 3: SCENE ORDERING ═══[/bold cyan]")
        edl = self._phase3_scene_ordering(script_data, refined_classifications, digests)
        
        # Save EDL
        output_file = self.output_folder / "edit_decision_list.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(edl, f, indent=2, ensure_ascii=False)
        
        self.console.print(f"\n[green]✓[/green] EDL saved: {output_file.name}")
        self._print_edl_summary(edl)
        
        return edl
    
    def _load_script(self) -> Optional[Dict[str, Any]]:
        """Load condensed script from Step 'script'."""
        script_folder = self.config.output_folder / "script"
        script_file = script_folder / "processed_script.json"
        
        if not script_file.exists():
            logger.warning("No script file found")
            return None
        
        with open(script_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_digests(self) -> List[Dict[str, Any]]:
        """Load all digest metadata from Step 4e and enrich with duration from final_metadata."""
        digest_folder = self.config.output_folder / "digest_metadata"
        metadata_folder = self.config.output_folder / "final_metadata"
        
        if not digest_folder.exists():
            logger.error(f"Digest folder not found: {digest_folder}")
            return []
        
        digests = []
        for digest_file in digest_folder.glob("*_digest.json"):
            with open(digest_file, 'r', encoding='utf-8') as f:
                digest = json.load(f)
            
            # Load duration from final_metadata
            video_id = digest.get('video_id', '')
            if video_id:
                metadata_file = metadata_folder / f"{video_id}_merged.json"
                if metadata_file.exists():
                    with open(metadata_file, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                        # Add duration_seconds from final_metadata
                        digest['duration_seconds'] = metadata.get('duration_seconds', 0)
                        logger.debug(f"Loaded duration for {video_id}: {digest['duration_seconds']}s")
                else:
                    logger.warning(f"No final_metadata found for {video_id}, duration will be 0")
                    digest['duration_seconds'] = 0
            
            digests.append(digest)
        
        return digests
    
    # ========================================================================
    # PHASE 1: BATCH CLASSIFICATION
    # ========================================================================
    
    def _phase1_batch_classification(
        self, 
        script_data: Optional[Dict[str, Any]], 
        digests: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Phase 1: Classify videos into scenes in batches of 10.
        
        Returns:
            List of batch results, each containing classified videos
        """
        # Split digests into batches
        batches = [digests[i:i + self.BATCH_SIZE] for i in range(0, len(digests), self.BATCH_SIZE)]
        
        self.console.print(f"Split {len(digests)} videos into {len(batches)} batches")
        
        batch_results = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=self.console
        ) as progress:
            task = progress.add_task("[cyan]Classifying batches...", total=len(batches))
            
            for i, batch in enumerate(batches, 1):
                progress.update(task, description=f"[cyan]Classifying batch {i}/{len(batches)}...")
                
                result = self._classify_batch(script_data, batch, i)
                batch_results.append(result)
                
                progress.advance(task)
        
        self.console.print(f"[green]✓[/green] Classified {len(batch_results)} batches")
        return batch_results
    
    def _classify_batch(
        self, 
        script_data: Optional[Dict[str, Any]], 
        batch: List[Dict[str, Any]], 
        batch_num: int
    ) -> Dict[str, Any]:
        """Classify a single batch of videos into scenes."""
        prompt = self._build_batch_classification_prompt()
        user_message = self._build_batch_user_message(script_data, batch, batch_num)
        
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.3,
                top_p=0.8,
                max_tokens=20000,
                stream=False
            )
            
            message = completion.choices[0].message
            
            # For DeepSeek-R1: content has the output, reasoning_content has the thinking
            # We want the content (final answer), not the reasoning
            response = ""
            if hasattr(message, 'content') and message.content:
                response = message.content
            
            if not response and hasattr(message, 'reasoning_content'):
                # Fallback: if no content, try reasoning_content
                response = message.reasoning_content
            
            if not response:
                raise ValueError("Empty response from LLM")
            
            # Parse JSON response
            parsed = self._parse_json_response(response)
            
            # Add batch metadata
            parsed["_batch_num"] = batch_num
            parsed["_video_count"] = len(batch)
            
            # Save debug file (save both if available)
            debug_file = self.output_folder / f"phase1_batch{batch_num}_debug.txt"
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(f"=== BATCH {batch_num} RESPONSE ===\n\n")
                if hasattr(message, 'reasoning_content') and message.reasoning_content:
                    f.write(f"--- Reasoning (thinking process) ---\n{message.reasoning_content}\n\n")
                if hasattr(message, 'content') and message.content:
                    f.write(f"--- Content (final answer) ---\n{message.content}\n")
            
            return parsed
            
        except Exception as e:
            logger.error(f"Batch {batch_num} classification failed: {e}")
            self.console.print(f"[red]✗[/red] Batch {batch_num} failed: {str(e)}")
            raise
    
    def _build_batch_classification_prompt(self) -> str:
        """Build the system prompt for batch classification."""
        return """You are a Professional Video Editor AI. Your task is to classify video clips into scenes based on their content.

## YOUR TASK

You will receive:
1. A script divided into 4 scenes (Scene One, Two, Three, Four)
2. A batch of 10 video clips with digest metadata

For each video, determine which scene it best fits into based on:
- Speech content (quotes from the video)
- Visual description (what's happening in the video)
- Location and activities
- Script scene keywords and narrative

## SCENE DESCRIPTIONS

**Scene One: Home Life & Preparation**
- Keywords: home, house, bedroom, living room, packing, organizing, family time
- Activities: packing boxes, organizing belongings, family conversations, final moments at home
- Typical speech: discussing moving plans, saying goodbye, organizing logistics

**Scene Two: The Journey**
- Keywords: car, road, highway, travel, driving, journey
- Activities: loading car, driving, road views, transition between locations
- Typical speech: travel conversations, observations during the drive

**Scene Three: Arrival & New Place**
- Keywords: new place, apartment, dorm, university, campus, moving in
- Activities: unloading, first impressions, exploring new space, setting up
- Typical speech: reactions to new place, planning where things go

**Scene Four: Settling In & Reflection**
- Keywords: unpacking, arranging, decorating, final setup, reflection
- Activities: organizing new space, putting things in place, personal moments
- Typical speech: reflections on the move, future plans, emotional moments

## OUTPUT FORMAT

Return ONLY valid JSON in this exact format:

```json
{
  "classifications": [
    {
      "video_id": "VID-xxx",
      "scene": "scene_one",
      "confidence": "high",
      "reasoning": "Brief explanation of why this video fits this scene"
    }
  ]
}
```

## CLASSIFICATION RULES

1. **scene** must be ONE of: "scene_one", "scene_two", "scene_three", "scene_four"
2. **confidence** must be ONE of: "high", "medium", "low"
3. **reasoning** should be concise (1-2 sentences max)
4. Every video must be classified - no skipping
5. Use speech quotes and visual activities as primary evidence
6. If a video doesn't clearly fit any scene, classify it to the most likely scene with "low" confidence

## CRITICAL RULES

- Classify ALL videos in the batch
- Be decisive - every video goes to exactly ONE scene
- Use "low" confidence if uncertain, but still make a classification
- Return ONLY the JSON object, nothing else"""
    
    def _build_batch_user_message(
        self, 
        script_data: Optional[Dict[str, Any]], 
        batch: List[Dict[str, Any]], 
        batch_num: int
    ) -> str:
        """Build the user message for batch classification."""
        message_parts = []
        
        # Add script context
        if script_data:
            message_parts.append("## SCRIPT\n")
            message_parts.append(script_data.get('condensed_text', ''))
            message_parts.append("\n\n")
        
        # Add batch info
        message_parts.append(f"## BATCH {batch_num} - {len(batch)} VIDEOS\n\n")
        
        # Add each video digest
        for i, digest in enumerate(batch, 1):
            video_id = digest.get('video_id', 'unknown')
            
            message_parts.append(f"### Video {i}: {video_id}\n\n")
            
            # Speech
            speech = digest.get('speech', {})
            if speech.get('has_speech'):
                quotes = speech.get('quotes', [])
                if quotes:
                    message_parts.append(f"**Speech:** {len(quotes)} quotes\n")
                    for quote in quotes[:4]:  # First 4 quotes
                        message_parts.append(f"  - \"{quote}\"\n")
                else:
                    message_parts.append("**Speech:** Has speech but no quotes extracted\n")
            else:
                message_parts.append("**Speech:** No speech detected\n")
            
            message_parts.append("\n")
            
            # Visual
            visual = digest.get('visual', {})
            primary_desc = visual.get('primary_description', 'No description')
            locations = visual.get('location', [])
            activities = visual.get('activities', [])
            
            message_parts.append(f"**Visual Description:** {primary_desc}\n")
            
            if locations:
                message_parts.append(f"**Locations:** {', '.join(locations[:3])}\n")
            
            if activities:
                message_parts.append(f"**Activities:** {activities[0]}\n")
                if len(activities) > 1:
                    message_parts.append(f"  Additional: {activities[1]}\n")
            
            message_parts.append("\n")
            
            # Technical
            technical = digest.get('technical', {})
            quality = technical.get('overall_quality', 'unknown')
            message_parts.append(f"**Quality:** {quality}\n")
            
            message_parts.append("\n---\n\n")
        
        message_parts.append("## YOUR TASK\n\n")
        message_parts.append("Classify each of these videos into the correct scene. Return the JSON classifications object.")
        
        return ''.join(message_parts)
    
    # ========================================================================
    # PHASE 2: GLOBAL REFINEMENT
    # ========================================================================
    
    def _phase2_global_refinement(
        self,
        script_data: Optional[Dict[str, Any]],
        batch_results: List[Dict[str, Any]],
        digests: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Phase 2: Review all batch classifications and fix inconsistencies.
        
        Returns:
            Dict mapping scene names to lists of video classifications
        """
        # Combine all batch classifications
        all_classifications = []
        for batch_result in batch_results:
            classifications = batch_result.get('classifications', [])
            all_classifications.extend(classifications)
        
        self.console.print(f"Reviewing {len(all_classifications)} classifications...")
        
        # Create digest lookup
        digest_lookup = {d['video_id']: d for d in digests}
        
        # Call LLM for global refinement
        refined = self._refine_classifications(script_data, all_classifications, digest_lookup)
        
        # Group by scene
        by_scene = {
            'scene_one': [],
            'scene_two': [],
            'scene_three': [],
            'scene_four': []
        }
        
        for classification in refined.get('refined_classifications', []):
            scene = classification.get('scene', 'scene_one')
            by_scene[scene].append(classification)
        
        # Print refinement stats
        self._print_refinement_stats(all_classifications, refined.get('refined_classifications', []))
        
        return by_scene
    
    def _refine_classifications(
        self,
        script_data: Optional[Dict[str, Any]],
        classifications: List[Dict[str, Any]],
        digest_lookup: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Call LLM to refine all classifications."""
        prompt = self._build_refinement_prompt()
        user_message = self._build_refinement_user_message(script_data, classifications, digest_lookup)
        
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.2,  # Lower temperature for refinement
                top_p=0.8,
                max_tokens=12000,  # Higher for refinement of all 31 videos
                stream=False
            )
            
            message = completion.choices[0].message
            
            # For DeepSeek-R1: prioritize content over reasoning_content
            response = ""
            if hasattr(message, 'content') and message.content:
                response = message.content
            
            if not response and hasattr(message, 'reasoning_content'):
                response = message.reasoning_content
            
            if not response:
                raise ValueError("Empty response from LLM")
            
            parsed = self._parse_json_response(response)
            
            # Save debug file
            debug_file = self.output_folder / "phase2_refinement_debug.txt"
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write("=== REFINEMENT RESPONSE ===\n\n")
                if hasattr(message, 'reasoning_content') and message.reasoning_content:
                    f.write(f"--- Reasoning ---\n{message.reasoning_content}\n\n")
                if hasattr(message, 'content') and message.content:
                    f.write(f"--- Content ---\n{message.content}\n")
            
            return parsed
            
        except Exception as e:
            logger.error(f"Global refinement failed: {e}")
            self.console.print(f"[red]✗[/red] Refinement failed: {str(e)}")
            # Return original classifications if refinement fails
            return {"refined_classifications": classifications}
    
    def _build_refinement_prompt(self) -> str:
        """Build the system prompt for global refinement."""
        return """You are a Senior Video Editor reviewing scene classifications. Your task is to fix any misclassified videos that ended up in the wrong scene due to batch processing.

## CONTEXT

Videos were classified in separate batches, which can lead to inconsistencies:
- Videos from the same real-world scene might be split across different classified scenes
- Low-confidence classifications might be incorrect
- Some videos might better fit a different scene when viewing the full picture

## YOUR TASK

Review ALL classifications and make corrections where needed. Focus on:

1. **Chronological Flow**: Home scenes should come before journey, journey before arrival, arrival before settling
2. **Content Consistency**: Videos with similar locations/activities should be in the same scene
3. **Low Confidence**: Review all "low" confidence classifications carefully
4. **Cross-Batch Issues**: Look for patterns where batch boundaries caused wrong classifications

## SCENE DESCRIPTIONS

**Scene One: Home Life & Preparation**
- Home, house, bedroom, packing, family time, organizing
- Should come FIRST chronologically

**Scene Two: The Journey**
- Car, road, driving, travel, loading vehicle
- Should come SECOND after home scenes

**Scene Three: Arrival & New Place**
- New place, apartment, dorm, first impressions, exploring
- Should come THIRD after journey

**Scene Four: Settling In & Reflection**
- Unpacking, arranging, decorating, reflection, future plans
- Should come LAST

## OUTPUT FORMAT

Return ONLY valid JSON:

```json
{
  "changes_made": [
    {
      "video_id": "VID-xxx",
      "old_scene": "scene_two",
      "new_scene": "scene_one",
      "reason": "Brief explanation"
    }
  ],
  "refined_classifications": [
    {
      "video_id": "VID-xxx",
      "scene": "scene_one",
      "confidence": "high",
      "reasoning": "Updated reasoning if changed"
    }
  ]
}
```

## RULES

1. If no changes needed, return empty "changes_made" array
2. Every video must appear in "refined_classifications"
3. Use the digest metadata provided to verify your decisions
4. Be conservative - only change classifications when there's clear evidence
5. Prioritize chronological flow and content consistency"""
    
    def _build_refinement_user_message(
        self,
        script_data: Optional[Dict[str, Any]],
        classifications: List[Dict[str, Any]],
        digest_lookup: Dict[str, Dict[str, Any]]
    ) -> str:
        """Build the user message for global refinement."""
        message_parts = []
        
        # Add script context
        if script_data:
            message_parts.append("## SCRIPT\n")
            message_parts.append(script_data.get('condensed_text', ''))
            message_parts.append("\n\n")
        
        # Group classifications by scene
        by_scene = {}
        for c in classifications:
            scene = c.get('scene', 'unknown')
            if scene not in by_scene:
                by_scene[scene] = []
            by_scene[scene].append(c)
        
        # Show current distribution
        message_parts.append("## CURRENT CLASSIFICATION DISTRIBUTION\n\n")
        for scene in ['scene_one', 'scene_two', 'scene_three', 'scene_four']:
            count = len(by_scene.get(scene, []))
            message_parts.append(f"**{scene}**: {count} videos\n")
        message_parts.append("\n")
        
        # Add all classifications with key digest info
        message_parts.append("## ALL CLASSIFICATIONS\n\n")
        
        for scene in ['scene_one', 'scene_two', 'scene_three', 'scene_four']:
            videos = by_scene.get(scene, [])
            if not videos:
                continue
            
            message_parts.append(f"### {scene.upper().replace('_', ' ')} ({len(videos)} videos)\n\n")
            
            for c in videos:
                video_id = c.get('video_id', 'unknown')
                confidence = c.get('confidence', 'unknown')
                reasoning = c.get('reasoning', 'No reasoning')
                
                message_parts.append(f"**{video_id}** (confidence: {confidence})\n")
                message_parts.append(f"  Classification: {reasoning}\n")
                
                # Add key digest info
                digest = digest_lookup.get(video_id)
                if digest:
                    speech = digest.get('speech', {})
                    if speech.get('has_speech') and speech.get('quotes'):
                        first_quote = speech['quotes'][0]
                        message_parts.append(f"  Speech: \"{first_quote[:60]}...\"\n")
                    
                    visual = digest.get('visual', {})
                    activities = visual.get('activities', [])
                    if activities:
                        message_parts.append(f"  Activity: {activities[0][:60]}\n")
                
                message_parts.append("\n")
            
            message_parts.append("\n")
        
        message_parts.append("## YOUR TASK\n\n")
        message_parts.append("Review these classifications and make any necessary corrections. Return the JSON with changes and refined classifications.")
        
        return ''.join(message_parts)
    
    def _print_refinement_stats(
        self,
        original: List[Dict[str, Any]],
        refined: List[Dict[str, Any]]
    ):
        """Print statistics about the refinement process."""
        # Count changes
        changes = 0
        orig_by_id = {c['video_id']: c for c in original}
        
        for r in refined:
            video_id = r['video_id']
            if video_id in orig_by_id:
                if orig_by_id[video_id]['scene'] != r['scene']:
                    changes += 1
        
        # Count by scene (before and after)
        orig_counts = {}
        refined_counts = {}
        
        for c in original:
            scene = c['scene']
            orig_counts[scene] = orig_counts.get(scene, 0) + 1
        
        for c in refined:
            scene = c['scene']
            refined_counts[scene] = refined_counts.get(scene, 0) + 1
        
        table = Table(title="Refinement Results")
        table.add_column("Scene", style="cyan")
        table.add_column("Before", style="yellow")
        table.add_column("After", style="green")
        table.add_column("Change", style="magenta")
        
        for scene in ['scene_one', 'scene_two', 'scene_three', 'scene_four']:
            before = orig_counts.get(scene, 0)
            after = refined_counts.get(scene, 0)
            delta = after - before
            delta_str = f"+{delta}" if delta > 0 else str(delta)
            table.add_row(scene, str(before), str(after), delta_str)
        
        self.console.print(table)
        self.console.print(f"[green]✓[/green] {changes} videos reclassified")
    
    # ========================================================================
    # PHASE 3: SCENE ORDERING
    # ========================================================================
    
    def _phase3_scene_ordering(
        self,
        script_data: Optional[Dict[str, Any]],
        by_scene: Dict[str, List[Dict[str, Any]]],
        digests: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Phase 3: Order videos within each scene.
        
        Returns:
            Complete EDL with ordered sequences
        """
        # Create digest lookup
        digest_lookup = {d['video_id']: d for d in digests}
        
        # Order each scene
        ordered_sequences = {}
        total_duration = 0
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=self.console
        ) as progress:
            task = progress.add_task("[cyan]Ordering scenes...", total=4)
            
            for scene_name in ['scene_one', 'scene_two', 'scene_three', 'scene_four']:
                progress.update(task, description=f"[cyan]Ordering {scene_name}...")
                
                videos = by_scene.get(scene_name, [])
                
                if not videos:
                    self.console.print(f"[yellow]⚠[/yellow] {scene_name}: No videos")
                    ordered_sequences[scene_name] = []
                    progress.advance(task)
                    continue
                
                ordered = self._order_scene(script_data, scene_name, videos, digest_lookup)
                ordered_sequences[scene_name] = ordered
                
                # Calculate scene duration
                scene_duration = sum(d['duration_seconds'] for d in ordered)
                total_duration += scene_duration
                
                self.console.print(f"[green]✓[/green] {scene_name}: {len(ordered)} videos, {scene_duration:.1f}s")
                
                progress.advance(task)
        
        # Build final EDL
        edl = {
            "sequence": [],
            "scenes": {},
            "estimated_duration_seconds": total_duration,
            "_meta": {
                "model": self.model,
                "processing_step": "5a_v2",
                "video_count": sum(len(v) for v in ordered_sequences.values()),
                "has_script": script_data is not None
            }
        }
        
        # Build sequential timeline
        current_time = 0
        for scene_name in ['scene_one', 'scene_two', 'scene_three', 'scene_four']:
            scene_videos = ordered_sequences[scene_name]
            scene_entries = []
            
            for video_data in scene_videos:
                entry = {
                    "video_id": video_data['video_id'],
                    "start_time_seconds": current_time,
                    "duration_seconds": video_data['duration_seconds'],
                    "scene": scene_name,
                    "reasoning": video_data.get('reasoning', '')
                }
                
                edl["sequence"].append(entry)
                scene_entries.append(entry)
                
                current_time += video_data['duration_seconds']
            
            edl["scenes"][scene_name] = {
                "video_count": len(scene_entries),
                "duration_seconds": sum(e['duration_seconds'] for e in scene_entries),
                "videos": [e['video_id'] for e in scene_entries]
            }
        
        return edl
    
    def _order_scene(
        self,
        script_data: Optional[Dict[str, Any]],
        scene_name: str,
        videos: List[Dict[str, Any]],
        digest_lookup: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Order videos within a single scene."""
        if len(videos) <= 1:
            # No ordering needed
            video_id = videos[0]['video_id']
            digest = digest_lookup.get(video_id, {})
            return [{
                'video_id': video_id,
                'duration_seconds': digest.get('duration_seconds', 0),
                'reasoning': videos[0].get('reasoning', '')
            }]
        
        prompt = self._build_scene_ordering_prompt()
        user_message = self._build_scene_ordering_user_message(script_data, scene_name, videos, digest_lookup)
        
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.3,
                top_p=0.8,
                max_tokens=6000,  # Higher for ordering many videos
                stream=False
            )
            
            message = completion.choices[0].message
            
            # For DeepSeek-R1: prioritize content over reasoning_content
            response = ""
            if hasattr(message, 'content') and message.content:
                response = message.content
            
            if not response and hasattr(message, 'reasoning_content'):
                response = message.reasoning_content
            
            if not response:
                raise ValueError("Empty response from LLM")
            
            parsed = self._parse_json_response(response)
            
            # Extract ordered video IDs
            ordered_ids = parsed.get('ordered_video_ids', [])
            
            # Build ordered list with durations
            ordered = []
            for video_id in ordered_ids:
                digest = digest_lookup.get(video_id, {})
                # Find original reasoning
                original = next((v for v in videos if v['video_id'] == video_id), {})
                
                ordered.append({
                    'video_id': video_id,
                    'duration_seconds': digest.get('duration_seconds', 0),
                    'reasoning': original.get('reasoning', '')
                })
            
            # Add any missing videos at the end
            ordered_id_set = set(ordered_ids)
            for video in videos:
                if video['video_id'] not in ordered_id_set:
                    digest = digest_lookup.get(video['video_id'], {})
                    ordered.append({
                        'video_id': video['video_id'],
                        'duration_seconds': digest.get('duration_seconds', 0),
                        'reasoning': video.get('reasoning', '')
                    })
            
            # Save debug file
            debug_file = self.output_folder / f"phase3_{scene_name}_debug.txt"
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(f"=== {scene_name.upper()} ORDERING ===\n\n")
                if hasattr(message, 'reasoning_content') and message.reasoning_content:
                    f.write(f"--- Reasoning ---\n{message.reasoning_content}\n\n")
                if hasattr(message, 'content') and message.content:
                    f.write(f"--- Content ---\n{message.content}\n")
            
            return ordered
            
        except Exception as e:
            logger.error(f"Scene ordering failed for {scene_name}: {e}")
            # Return original order with durations
            ordered = []
            for video in videos:
                digest = digest_lookup.get(video['video_id'], {})
                ordered.append({
                    'video_id': video['video_id'],
                    'duration_seconds': digest.get('duration_seconds', 0),
                    'reasoning': video.get('reasoning', '')
                })
            return ordered
    
    def _build_scene_ordering_prompt(self) -> str:
        """Build the system prompt for scene ordering."""
        return """You are a Professional Video Editor. Your task is to order video clips within a single scene to create a smooth narrative flow.

## YOUR TASK

You will receive:
1. A scene description from the script
2. A list of video clips that belong to this scene
3. Digest metadata for each clip (speech, visual, activities)

Order these clips to create the most logical and engaging sequence.

## ORDERING PRINCIPLES

1. **Chronological Flow**: Events should follow a logical timeline
2. **Narrative Arc**: Build tension/interest, don't front-load all the best content
3. **Smooth Transitions**: Similar content or locations should be adjacent
4. **Speech Continuity**: If videos have related dialogue, keep them together
5. **Visual Variety**: Mix different shot types and angles when possible

## OUTPUT FORMAT

Return ONLY valid JSON:

```json
{
  "ordered_video_ids": ["VID-xxx", "VID-yyy", "VID-zzz"],
  "reasoning": "Brief explanation of the ordering logic (2-3 sentences)"
}
```

## RULES

1. Include ALL video IDs provided
2. Each video ID should appear exactly once
3. Order should be optimal for narrative flow
4. Reasoning should explain the key ordering decisions"""
    
    def _build_scene_ordering_user_message(
        self,
        script_data: Optional[Dict[str, Any]],
        scene_name: str,
        videos: List[Dict[str, Any]],
        digest_lookup: Dict[str, Dict[str, Any]]
    ) -> str:
        """Build the user message for scene ordering."""
        message_parts = []
        
        # Add scene context from script
        if script_data:
            scenes_text = script_data.get('condensed_text', '')
            # Extract this scene's description (rough heuristic)
            scene_num = scene_name.split('_')[1]  # e.g., "one" from "scene_one"
            scene_title = f"Scene {scene_num.capitalize()}"
            
            if scene_title in scenes_text:
                start = scenes_text.find(scene_title)
                end = scenes_text.find("Scene ", start + 10)
                if end == -1:
                    end = len(scenes_text)
                scene_context = scenes_text[start:end].strip()
                
                message_parts.append(f"## SCENE CONTEXT\n\n{scene_context}\n\n")
        
        message_parts.append(f"## VIDEOS TO ORDER ({len(videos)} clips)\n\n")
        
        # List each video with digest
        for i, video in enumerate(videos, 1):
            video_id = video.get('video_id', 'unknown')
            
            message_parts.append(f"### {i}. {video_id}\n\n")
            
            # Get digest
            digest = digest_lookup.get(video_id)
            if digest:
                # Speech
                speech = digest.get('speech', {})
                if speech.get('has_speech') and speech.get('quotes'):
                    message_parts.append("**Speech:**\n")
                    for quote in speech['quotes'][:3]:
                        message_parts.append(f"  - \"{quote}\"\n")
                    message_parts.append("\n")
                
                # Visual
                visual = digest.get('visual', {})
                activities = visual.get('activities', [])
                if activities:
                    message_parts.append(f"**Activity:** {activities[0]}\n")
                
                locations = visual.get('location', [])
                if locations:
                    message_parts.append(f"**Location:** {', '.join(locations[:2])}\n")
                
                message_parts.append("\n")
            
            message_parts.append("---\n\n")
        
        message_parts.append("## YOUR TASK\n\n")
        message_parts.append(f"Order these {len(videos)} videos to create the best narrative flow for {scene_name}. Return the JSON with ordered video IDs.")
        
        return ''.join(message_parts)
    
    # ========================================================================
    # UTILITIES
    # ========================================================================
    
    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON from LLM response, handling markdown code blocks."""
        # Remove markdown code blocks
        if '```json' in response:
            start = response.find('```json') + 7
            end = response.find('```', start)
            response = response[start:end].strip()
        elif '```' in response:
            start = response.find('```') + 3
            end = response.find('```', start)
            response = response[start:end].strip()
        
        # Clean up common issues
        response = response.strip()
        
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            logger.error(f"Response was: {response[:500]}...")
            raise ValueError(f"Failed to parse JSON: {e}")
    
    def _print_edl_summary(self, edl: Dict[str, Any]):
        """Print a summary table of the EDL."""
        table = Table(title="Final EDL Summary")
        table.add_column("Scene", style="cyan")
        table.add_column("Videos", style="yellow")
        table.add_column("Duration", style="green")
        
        scenes = edl.get('scenes', {})
        for scene_name in ['scene_one', 'scene_two', 'scene_three', 'scene_four']:
            scene = scenes.get(scene_name, {})
            count = scene.get('video_count', 0)
            duration = scene.get('duration_seconds', 0)
            table.add_row(scene_name, str(count), f"{duration:.1f}s")
        
        total_videos = sum(s.get('video_count', 0) for s in scenes.values())
        total_duration = edl.get('estimated_duration_seconds', 0)
        table.add_row("[bold]TOTAL[/bold]", f"[bold]{total_videos}[/bold]", f"[bold]{total_duration:.1f}s[/bold]")
        
        self.console.print(table)
