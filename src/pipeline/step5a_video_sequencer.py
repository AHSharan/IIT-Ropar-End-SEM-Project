"""
Step 5a: Video Sequencer - LLM-based video sequencing and EDL generation.

Takes condensed script + video summaries and generates Edit Decision List (EDL)
showing which videos to use, in what order, and how they align with the script.
"""

import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Any, Optional

from openai import OpenAI
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.console import Console

from config import PipelineConfig

logger = logging.getLogger(__name__)


class Step5aVideoSequencer:
    """Generate Edit Decision List (EDL) using LLM to sequence videos based on script."""
    
    # Default NVIDIA API settings
    DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
    DEFAULT_MODEL = "deepseek-ai/deepseek-r1"
    DEFAULT_API_KEY = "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"
    
    def __init__(
        self,
        config: PipelineConfig,
        api_key: Optional[str] = None,
        model: Optional[str] = None
    ):
        """
        Initialize the video sequencer.
        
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
        
        self.console.print(f"[cyan]Initializing Video Sequencer (Step 5a)...[/cyan]")
        self.console.print(f"  Model: [yellow]{self.model}[/yellow]")
        self.console.print(f"  Base URL: [yellow]{self.base_url}[/yellow]")
        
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
        
        logger.info(f"Step 5a Video Sequencer initialized")
        logger.info(f"  Model: {self.model}")
        logger.info(f"  Output: {self.output_folder}")
    
    def process(self) -> Dict[str, Any]:
        """
        Generate Edit Decision List (EDL) from script and video summaries.
        
        Returns:
            EDL data structure
        """
        logger.info("=" * 60)
        logger.info("STEP 5A: VIDEO SEQUENCING (LLM-based)")
        logger.info("=" * 60)
        
        # Load condensed script
        script_data = self._load_script()
        
        if script_data:
            self.console.print(f"[green]✓[/green] Script loaded: {len(script_data.get('condensed_text', ''))} chars")
        else:
            self.console.print(f"[yellow]⚠[/yellow] No script - will sequence based on video content only")
        
        # Load video summaries
        video_summaries = self._load_video_summaries()
        
        if not video_summaries:
            logger.error("No video summaries found. Run Step 4c first.")
            return None
        
        self.console.print(f"[cyan]Loaded {len(video_summaries)} video summaries[/cyan]")
        
        # Generate EDL with LLM
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            console=self.console
        ) as progress:
            task = progress.add_task("[cyan]Generating Edit Decision List with LLM...", total=None)
            
            edl = self._generate_edl_with_llm(script_data, video_summaries)
            
            progress.update(task, description="[green]✓ EDL generation complete")
        
        # Save EDL
        output_file = self.output_folder / "edit_decision_list.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(edl, f, indent=2, ensure_ascii=False)
        
        self.console.print(f"[green]✓[/green] EDL saved: {output_file.name}")
        self.console.print(f"  Videos sequenced: {len(edl.get('sequence', []))}")
        self.console.print(f"  Total duration: {edl.get('estimated_duration_seconds', 0)} seconds")
        
        return edl
    
    def _load_script(self) -> Optional[Dict[str, Any]]:
        """Load condensed script from Step 'script'."""
        script_folder = self.config.output_folder / "script"
        script_file = script_folder / "processed_script.json"
        
        if not script_file.exists():
            self.console.print("[yellow]⚠[/yellow] No script file found. Proceeding without script.")
            logger.warning("No script file found at {script_file}")
            return None
        
        with open(script_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_video_summaries(self) -> List[Dict[str, Any]]:
        """Load all video summaries from Step 4c and enrich with duration from final_metadata."""
        summaries_folder = self.config.output_folder / "llm_summaries"
        metadata_folder = self.config.output_folder / "final_metadata"
        
        if not summaries_folder.exists():
            logger.error(f"Summaries folder not found: {summaries_folder}")
            return []
        
        summaries = []
        for summary_file in summaries_folder.glob("*_summary.json"):
            with open(summary_file, 'r', encoding='utf-8') as f:
                summary = json.load(f)
            
            # Get video_id and load duration from final_metadata
            video_id = summary.get('video_id', '')
            if video_id:
                metadata_file = metadata_folder / f"{video_id}_merged.json"
                if metadata_file.exists():
                    with open(metadata_file, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                        # Add duration_seconds from final_metadata
                        summary['duration_seconds'] = metadata.get('duration_seconds', 0)
                        logger.debug(f"Loaded duration for {video_id}: {summary['duration_seconds']}s")
                else:
                    logger.warning(f"No final_metadata found for {video_id}, duration will be 0")
                    summary['duration_seconds'] = 0
            
            summaries.append(summary)
        
        return summaries
    
    def _generate_edl_with_llm(
        self, 
        script_data: Optional[Dict[str, Any]], 
        video_summaries: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate EDL using LLM."""
        prompt = self._build_sequencing_prompt()
        user_message = self._build_user_message(script_data, video_summaries)
        
        try:
            self.console.print(f"[cyan]Calling LLM for video sequencing...[/cyan]")
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.3,  # Lower temperature for more consistent sequencing
                top_p=0.8,
                max_tokens=8000,
                stream=False
            )
            
            # Extract response (content for output, not reasoning)
            message = completion.choices[0].message
            response = message.content
            
            if not response and hasattr(message, 'reasoning_content'):
                response = message.reasoning_content
            
            if not response:
                raise ValueError("Empty response from LLM")
            
            self.console.print(f"[green]✓[/green] LLM response received ({len(response)} chars)")
            
            # Debug: Save raw response
            debug_file = self.config.output_folder / "step5a_debug_response.txt"
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(f"=== MESSAGE ATTRIBUTES ===\n")
                f.write(f"Has content: {hasattr(message, 'content')}\n")
                f.write(f"Has reasoning_content: {hasattr(message, 'reasoning_content')}\n")
                f.write(f"\n=== RESPONSE ===\n")
                f.write(response)
            logger.info(f"Debug response saved to: {debug_file}")
            
            # Parse JSON response
            parsed_edl = self._parse_llm_response(response)
            
            # Fix V1 timing if LLM set all to 0
            parsed_edl = self._fix_v1_timing(parsed_edl, video_summaries)
            
            # Add metadata
            parsed_edl["_meta"] = {
                "model": self.model,
                "processing_step": "5a",
                "video_count": len(video_summaries),
                "has_script": script_data is not None
            }
            
            return parsed_edl
            
        except Exception as e:
            logger.error(f"LLM processing failed: {e}")
            self.console.print(f"[red]✗[/red] LLM failed: {str(e)}")
            raise
    
    def _build_sequencing_prompt(self) -> str:
        """Build the system prompt for video sequencing."""
        return """You are a Professional Video Editor AI. Your task is to create an Edit Decision List (EDL) that sequences video clips according to a script.

## ABSOLUTE REQUIREMENTS

1. **USE 28+ VIDEOS (90%+)** - Your EDL must contain at least 28 clips
2. **FOLLOW SCRIPT SCENE ORDER** - Process scenes sequentially: Scene One → Scene Two → Scene Three → Scene Four
3. **MATCH CONTENT TO SCENES** - Check keywords and narrative summary to find the RIGHT scene for each video

## CRITICAL WORKFLOW: PROCESS SCENE BY SCENE

**DO NOT randomly place videos. Follow this exact process:**

### STEP 1: Identify videos for SCENE ONE FIRST
- Look for keywords: "home", "packing", "packed luggage", "excited", "moving", "college", "leaving"
- Look for speech: "going to college", "emotional", "journey", "hostel"
- Look for visual: bedroom, bags, indoor home setting
- **PLACE THESE AT THE START** (positions 1-8)

### STEP 2: Then find videos for SCENE TWO
- Look for keywords: "arrival", "coordinator", "lift", "elevator", "hallway", "room", "first time"
- Look for visual: hallways, doors, new room, unpacking
- **PLACE THESE AFTER SCENE ONE** (positions 9-15)

### STEP 3: Then find videos for SCENE THREE
- Look for keywords: "food", "friends", "going out", "night", "walk", "hostel", "outside"
- Look for visual: outdoor, restaurant, night time, group activities
- **PLACE THESE AFTER SCENE TWO** (positions 16-22)

### STEP 4: Finally find videos for SCENE FOUR
- Look for keywords: "cooking", "maggi", "kitchen", "discussing", "reflection", "closing", "conclusion"
- Look for speech: direct address, concluding thoughts
- **PLACE THESE AT THE END** (positions 23-28)

## MATCHING RULES

1. **Check narrative_summary**: Does it describe the scene content?
2. **Check speech_summary**: Does the person talk about this scene's topic?
3. **Check keywords**: Do they match the scene's theme?
4. **Use FULL VIDEOS** - Do NOT cut or trim. Use complete duration from metadata.

## EDL OUTPUT STRUCTURE (STRICT JSON)

**CRITICAL: SEQUENTIAL V1 TIMING (NO GAPS ALLOWED)**

You MUST calculate `start_time_seconds` correctly to avoid timeline gaps:

**V1 TIMING RULES:**
1. First V1 clip: `start_time_seconds = 0`
2. Second V1 clip: `start_time_seconds = first_V1_duration` (e.g., if first clip is 127s, second starts at 127s)
3. Third V1 clip: `start_time_seconds = first_V1_duration + second_V1_duration` (e.g., 127s + 49s = 176s)
4. **NO GAPS BETWEEN V1 CLIPS** - They must play continuously

**V2 TIMING RULES:**
1. V2 clips overlay DURING V1 clips (not after)
2. V2 `start_time_seconds` must be BETWEEN current V1 start and next V1 start
3. Example: If V1 is 0-127s, place V2 overlays between 0-127s (e.g., 20s, 80s)

**CALCULATION EXAMPLE:**
```
Video durations from metadata:
- VID_A (V1, a-roll): 127s
- VID_B (V2, b-roll): 4s  
- VID_C (V1, a-roll): 49s
- VID_D (V2, b-roll): 6s

Correct timing:
1. VID_A (V1): start_time_seconds = 0 (plays 0-127s)
2. VID_B (V2): start_time_seconds = 20 (overlay at 20s during VID_A)
3. VID_C (V1): start_time_seconds = 127 (plays 127-176s, NO GAP after VID_A)
4. VID_D (V2): start_time_seconds = 140 (overlay at 140s during VID_C)
```

```json
{
  "project_title": "Video Project Name",
  "script_alignment": "How well videos match script (1-10 score)",
  "videos_used": 30,
  "videos_excluded": 1,
  "sequence": [
    {
      "position": 1,
      "video_id": "VID_A",
      "track": "V1",
      "role": "a-roll",
      "start_time_seconds": 0,
      "script_reference": "Scene One: The Home",
      "reason": "Opening scene, duration 127s",
      "transition_in": "cut",
      "transition_out": "cut"
    },
    {
      "position": 2,
      "video_id": "VID_B",
      "track": "V2",
      "role": "b-roll",
      "start_time_seconds": 20,
      "script_reference": "Show packed luggage",
      "reason": "Overlay at 20s during first V1 clip",
      "transition_in": "dissolve",
      "transition_out": "dissolve"
    },
    {
      "position": 3,
      "video_id": "VID_C",
      "track": "V1",
      "role": "a-roll",
      "start_time_seconds": 127,
      "script_reference": "Scene Two: Travel",
      "reason": "Second V1 starts immediately after first (127s), NO GAP",
      "transition_in": "cut",
      "transition_out": "dissolve"
    }
    },
    {
      "position": 3,
      "video_id": "VID_20240730_145021",
      "track": "V1",
      "role": "a-roll",
      "start_time_seconds": 127,
      "script_reference": "Scene Two: Car drive to hostel",
      "reason": "Second A-roll segment starts after first V1 clip (127s)",
      "transition_in": "cut",
      "transition_out": "dissolve"
    }
  ],
  "total_duration_seconds": 450,
  "excluded_videos": [
    {"video_id": "VID_corrupted", "reason": "File appears corrupted or black screen"}
  ],
  "notes": "V2 overlays are interspersed throughout timeline, not dumped at end."
}
```

**OVERLAY PLACEMENT RULES:**
- Place V2 clips strategically during V1 clips to add visual interest
- When narrator mentions something, overlay relevant B-roll at that moment
- Spread B-roll throughout the timeline, don't dump at end
- Calculate start_time_seconds: For V1 = sum of previous V1 durations, For V2 = strategic overlay time

**IMPORTANT**: Do NOT add "estimated_duration_seconds" or "duration_seconds" fields to clips - we will use full video duration from metadata.

## SEQUENCING RULES

### 1. SCRIPT CHRONOLOGY (MOST IMPORTANT)
- **Process scenes IN ORDER**: Scene One → Scene Two → Scene Three → Scene Four
- **DO NOT put home videos at the end** - they belong in Scene One at the START
- **DO NOT put cooking/conclusion videos in the middle** - they belong in Scene Four at the END
- Match content to the correct scene FIRST, then refine placement within that scene

### 2. TRACK ASSIGNMENT (CRITICAL - AVOID MISCLASSIFICATION)

**V1 (Main Track) = A-roll:**
- Person speaking to camera (direct address)
- Interview/vlog style footage
- Main narrative content with speech
- Any video where narrator explains the story
- **CHECK**: Has speech? Shows person talking? → V1

**V2 (Overlay Track) = B-roll:**
- Silent establishing shots (no narration)
- Object closeups (luggage, food, rooms)
- Environmental footage (streets, buildings)
- Cutaway shots that support narration
- **CHECK**: No person talking to camera? Visual only? → V2

**IMPORTANT**: Many videos have BOTH speech and visuals. Classify based on PRIMARY purpose:
- If person addresses camera even briefly → V1 (a-roll)
- Only if purely visual with no direct address → V2 (b-roll)

### 3. EXCLUSION POLICY
- **ONLY exclude if**: File is corrupted, completely black, or unintelligible audio
- **DO NOT exclude** low quality, blurry, or "filler" videos - use them as B-roll instead
- Target: Use 28+ out of 31 videos (90%+)

### 4. TRANSITIONS
- **cut**: Standard edit (most common)
- **dissolve**: Smooth transition between scenes
- **fade**: Scene endings/beginnings

### 5. VIDEO USAGE REQUIREMENTS (MOST IMPORTANT)
- **MANDATORY**: Sequence array must have minimum 90% of videos can have higher if required
- **USE FULL VIDEOS**: Each video plays complete duration from metadata
- **PLACEMENT STRATEGY**: 
  - Has speech? → V1 A-roll (main timeline)
  - No speech? → V2 B-roll (overlay)
  - Matches script location? → Place in that scene
  - Shows objects/people? → Place where script mentions them
  - Weak match? → Still include as B-roll filler
- **ONLY 3 EXCLUSIONS ALLOWED**: Corrupted files, completely black, or system errors
- **VERIFY COUNT**: After generating, check sequence.length >= 28. If not, ADD MORE VIDEOS.
- Later editing (Step 6) will handle cutting/trimming

### 6. EXCLUSIONS (RARE)
- Only exclude videos if:
  - Completely black/corrupted
  - Audio is unintelligible static
  - Content is offensive/inappropriate
- Document exclusions in "excluded_videos" with clear reason

## MATCHING STRATEGY

For each script section:
1. **Identify keywords** - what does script talk about?
2. **Find matching videos** - check keywords, visual_keywords, narrative_summary
3. **Check roll type** - does script need A-roll (talking) or B-roll (visuals)?
4. **Sequence logically** - follow script chronology
5. **Explain match** - write clear reason why this video fits here

## EXAMPLE WORKFLOW

**STEP 1: Process Scene One ("The Home")**
Read script: "Starting at home, I share my excitement about moving. Show packed luggage transitioning to smooth car drive clips."

Find matching videos by checking narrative_summary and keywords:
- VID_011231: "packed bags", "emotional preparation", "college move" → PERFECT MATCH for Scene One opening (V1, position 1)
- VID_011213: "bedroom setting", "direct address", "hosting" → Scene One continuation (V1, position 2)
- VID_135215: "luggage close-up" → B-roll for "packed luggage" (V2, position 3, overlay during pos 1-2)
- VID_144828: "car", "drive" → Transition to travel (V2, position 4)

**STEP 2: Process Scene Two ("Arrival Process")**
Read script: "Meet coordinator in indoor space. Take lift to room. Brief tour of the hostel room."

Find matching videos:
- VID_161319: "hallway", "luggage" → Arrival at hostel (V1, position 5)
- VID_162143: "new room", "excited" → Room tour (V1, position 6)
- VID_155153: "hostel sign", "note" → Arrival B-roll (V2, position 7)

Continue for Scene Three and Scene Four...

## CRITICAL: VERIFY SCENE PLACEMENT

Before finalizing, check:
- ✓ Home/packing videos (011231, 011213) are in positions 1-8 (Scene One)
- ✓ Arrival/room videos are in positions 9-15 (Scene Two)
- ✓ Going out/activities are in positions 16-22 (Scene Three)
- ✓ Cooking/conclusion videos are in positions 23-28 (Scene Four)

**DO NOT put home videos at position 20+. They belong at the START.**

Script says 'Transition: Car clips during smooth drive'
- VID_142000: car footage → MATCH (B-roll or A-roll depending on audio)"

Output your JSON EDL now."""

    def _build_user_message(
        self, 
        script_data: Optional[Dict[str, Any]], 
        video_summaries: List[Dict[str, Any]]
    ) -> str:
        """Build the user message with script and video data."""
        
        # Format script
        if script_data and 'condensed_text' in script_data:
            script_section = f"""## CONDENSED SCRIPT (FINAL TRUTH - FOLLOW THIS STRUCTURE)

```
{script_data['condensed_text']}
```

Original length: {script_data.get('original_length', 'unknown')} characters
"""
        else:
            script_section = "## NO SCRIPT PROVIDED\n\nSequence videos in logical narrative order based on their content."
        
        # Format video summaries
        video_section = "## AVAILABLE VIDEOS\n\n"
        for i, summary in enumerate(video_summaries, 1):
            duration = summary.get('duration_seconds', 0)
            video_section += f"""### Video {i}: {summary.get('video_id', 'unknown')}
- **Duration**: {duration} seconds
- **Roll Type**: {summary.get('primary_roll_type', 'unknown')}
- **Content**: {summary.get('content_type', 'unknown')}
- **Narrative**: {summary.get('narrative_summary', 'No summary')}
- **Speech**: {summary.get('speech_summary', 'No speech')}
- **Keywords**: {', '.join(summary.get('keywords', []))}
- **Visual Keywords**: {', '.join(summary.get('visual_keywords', []))}
- **Quality**: {summary.get('quality_score', 0)}/1.0
- **Sequencing Hint**: {summary.get('sequencing_recommendation', {}).get('best_position', 'any')} - {summary.get('sequencing_recommendation', {}).get('reason', '')}

"""
        
        return f"""{script_section}

{video_section}

Now generate the Edit Decision List (EDL) in JSON format. Remember: THE SCRIPT IS THE FINAL TRUTH. Match every video to the script structure."""
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON from LLM response."""
        import re
        
        # Clean up response
        cleaned = response.strip()
        
        # Remove markdown code blocks
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1]
        if "```" in cleaned:
            cleaned = cleaned.split("```")[0]
        
        # Remove JSON comments (// style)
        # This removes lines that start with // and inline comments
        cleaned = re.sub(r'//.*?$', '', cleaned, flags=re.MULTILINE)
        
        # Find JSON boundaries
        start_idx = cleaned.find("{")
        end_idx = cleaned.rfind("}") + 1
        
        if start_idx == -1 or end_idx == 0:
            raise ValueError("No JSON found in LLM response")
        
        json_str = cleaned[start_idx:end_idx]
        
        return json.loads(json_str)
    
    def _fix_v1_timing(
        self, 
        edl: Dict[str, Any], 
        video_summaries: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Fix V1 clip timing if LLM set all to 0.
        Recalculates sequential start times based on actual video durations.
        """
        sequence = edl.get('sequence', [])
        
        # Create duration lookup
        duration_map = {}
        for summary in video_summaries:
            video_id = summary.get('video_id', '')
            duration = summary.get('duration_seconds', 0)
            duration_map[video_id] = duration
        
        # Check if all V1 clips have start_time_seconds = 0
        v1_clips = [clip for clip in sequence if clip.get('track') == 'V1']
        if len(v1_clips) > 1 and all(clip.get('start_time_seconds', 0) == 0 for clip in v1_clips):
            logger.info("Detected all V1 clips at 0s - recalculating sequential timing")
            
            # Recalculate V1 timing sequentially
            current_time = 0
            for clip in sequence:
                if clip.get('track') == 'V1':
                    clip['start_time_seconds'] = current_time
                    video_id = clip.get('video_id', '')
                    duration = duration_map.get(video_id, 0)
                    current_time += duration
                    logger.debug(f"V1 clip {video_id}: start={clip['start_time_seconds']}s, duration={duration}s")
            
            # Update total duration
            edl['total_duration_seconds'] = current_time
            logger.info(f"Fixed V1 timing: total duration = {current_time}s")
        
        return edl
