"""
Script Processor: Condenses and structures script files for video sequencing.

Takes raw TXT script and uses LLM to create a condensed, structured format 
that Step 5a can use to match video clips to narrative intent.
"""

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
import os

from openai import OpenAI  # NVIDIA API is OpenAI-compatible
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.console import Console

from config import PipelineConfig

logger = logging.getLogger(__name__)


class ScriptProcessor:
    """Process and condense script files using LLM."""
    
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
        Initialize the script processor.
        
        Args:
            config: Pipeline configuration
            api_key: NVIDIA API key (optional, uses default if not provided)
            model: LLM model to use (default: deepseek-r1)
        """
        self.config = config
        
        # API configuration
        self.api_key = api_key or os.getenv("NVIDIA_API_KEY") or self.DEFAULT_API_KEY
        self.model = model or self.DEFAULT_MODEL
        self.base_url = self.DEFAULT_BASE_URL
        
        # Output folder
        self.output_folder = config.output_folder / "script"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize Rich console first
        self.console = Console()
        
        self.console.print(f"[cyan]Initializing Script Processor...[/cyan]")
        self.console.print(f"  Model: [yellow]{self.model}[/yellow]")
        self.console.print(f"  Base URL: [yellow]{self.base_url}[/yellow]")
        self.console.print(f"  API Key: [yellow]{self.api_key[:20] if self.api_key else 'None'}...[/yellow]")
        
        # Initialize OpenAI-compatible client for NVIDIA API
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
        
        logger.info(f"Script Processor initialized")
        logger.info(f"  Model: {self.model}")
        logger.info(f"  Base URL: {self.base_url}")
        logger.info(f"  API Key: {self.api_key[:20]}...")
        logger.info(f"  Input: {config.script_path}")
        logger.info(f"  Output: {self.output_folder}")
    
    def process(self) -> Optional[Dict[str, Any]]:
        """
        Process the script file using LLM.
        
        Returns:
            Processed script data or None if no script provided
        """
        if not self.config.script_path or not self.config.script_path.exists():
            logger.info("No script file provided - skipping script processing")
            return None
        
        logger.info("=" * 60)
        logger.info("SCRIPT PROCESSING (LLM-based)")
        logger.info("=" * 60)
        
        # Read raw script
        raw_script = self._read_script()
        logger.info(f"Raw script length: {len(raw_script)} characters")
        
        # Process script with LLM
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            console=self.console
        ) as progress:
            task = progress.add_task("[cyan]Analyzing script with LLM...", total=None)
            
            processed_script = self._process_script_with_llm(raw_script)
            
            progress.update(task, description="[green]✓ Script analysis complete")
        
        # Save processed script
        output_file = self.output_folder / "processed_script.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(processed_script, f, indent=2, ensure_ascii=False)
        
        self.console.print(f"[green]✓[/green] Script processed: {output_file.name}")
        self.console.print(f"  Original: {len(raw_script)} chars")
        self.console.print(f"  Condensed: {len(processed_script['condensed_text'])} chars")
        self.console.print(f"  Compression: {int(len(processed_script['condensed_text']) / len(raw_script) * 100)}%")
        
        return processed_script
    
    def _read_script(self) -> str:
        """Read the raw script file."""
        with open(self.config.script_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def _process_script_with_llm(self, raw_script: str) -> Dict[str, Any]:
        """
        Process raw script using LLM for intelligent condensing.
        
        Args:
            raw_script: Raw script text
            
        Returns:
            Structured script dictionary
        """
        prompt = self._build_script_prompt()
        
        user_message = f"""Analyze and condense this video script:

```
{raw_script}
```

Generate the JSON analysis now."""

        try:
            self.console.print(f"[cyan]Calling NVIDIA API...[/cyan]")
            self.console.print(f"  Model: [yellow]{self.model}[/yellow]")
            logger.info(f"Calling NVIDIA API with model: {self.model}")
            # Call NVIDIA API
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.5,
                top_p=0.7,
                max_tokens=3000,
                stream=False  # No streaming for script processing
            )
            
            # DeepSeek-R1 uses both reasoning_content (thinking) and content (output)
            # We want the content (the actual JSON output), not the reasoning
            message = completion.choices[0].message
            response = message.content
            
            # If content is None, try reasoning_content as fallback
            if not response and hasattr(message, 'reasoning_content'):
                response = message.reasoning_content
            
            if not response:
                raise ValueError("Empty response from LLM")
            
            self.console.print(f"[green]✓[/green] LLM response received ({len(response)} chars)")
            
            # Parse JSON response
            parsed_response = self._parse_llm_response(response)
            
            # Add metadata
            parsed_response["original_length"] = len(raw_script)
            parsed_response["source_file"] = str(self.config.script_path)
            parsed_response["_meta"] = {
                "model": self.model,
                "processing_step": "script"
            }
            
            return parsed_response
            
        except Exception as e:
            logger.error(f"LLM processing failed: {e}")
            self.console.print(f"[yellow]⚠[/yellow] LLM failed: {str(e)}")
            self.console.print("[yellow]Using fallback rule-based processing...[/yellow]")
            # Fallback to basic processing
            return self._fallback_processing(raw_script)
    
    def _build_script_prompt(self) -> str:
        """Build the system prompt for script processing."""
        return """You are a Script Condenser. Your task is to take any script (voiceover, narration, dialogue, talking points, etc.) and create a condensed version that preserves the core message and narrative flow.

## IMPORTANT: HANDLING UNSTRUCTURED INPUT

Scripts can be VERY vague and unstructured:
- Random thoughts without clear organization
- Stream-of-consciousness writing
- Bullet points mixed with paragraphs
- Missing context or incomplete sentences
- No clear scene breaks or structure

Your job is to:
1. **Identify important details** - names, locations, events, key facts (never remove these!)
2. **Create logical structure** - organize vague content into coherent flow
3. **Add clarity** - turn rambling into clear narrative
4. **Preserve meaning** - even if input is messy, output should maintain all key information

## TASK

Read the script and condense it to approximately 30-40% of the original length while:
- Keeping ALL important details (names, places, dates, key facts)
- Preserving important quotes or dialogue
- Creating logical structure even if original is disorganized
- Removing redundancy, filler words, and repetitive explanations
- Writing as continuous, natural prose with clear flow

## OUTPUT FORMAT (JSON)

```json
{
  "condensed_text": "Your condensed version of the script goes here. Write it as natural, flowing prose that maintains the original voice and key messages..."
}
```

## RULES

1. Start response with `{` and end with `}`
2. Output ONLY valid JSON - no markdown code blocks
3. `condensed_text` should be a single string with the condensed script
4. NEVER remove important details (names, locations, specific facts)
5. Create structure if original lacks it (use scene breaks, logical grouping)
6. Keep paragraph breaks for readability (use \\n\\n)
7. Aim for 30-40% of original length
8. Focus on clarity and coherence

## EXAMPLES

**Example 1: Voiceover Script**

Input:
```
Scene One - Moving Day Preparation

Hey everyone, so today I wanted to talk about something really important that happened to me. I've been thinking about this for a while now, and I finally decided to share it with you all. The thing is, I'm moving to a new hostel today, and I've been packing all morning. It's been quite a challenge, honestly.

The problem is that it started raining heavily around noon, and it hasn't stopped since. This is making everything so much more complicated than I expected. The rain is really coming down hard.

Visual Narration: Show suitcase, packing items, looking out window at rain

Scene Two - The Logistics Problem

Now, here's another issue I need to explain. The hostel I'm moving to is located on top of a hill. A really steep hill. So carrying all this luggage up there in the rain is going to be incredibly difficult. I'm honestly worried about how I'm going to manage this.
```

Output:
```json
{
  "condensed_text": "Scene One - Moving Day Preparation\n\nI'm moving to a new hostel today and have been packing all morning. It started raining heavily at noon and hasn't stopped, making everything more complicated.\n\nVisuals: suitcase, packing, rain outside window\n\nScene Two - The Logistics Problem\n\nThe hostel is on a steep hilltop, so carrying luggage up there in the rain will be incredibly difficult."
}
```

**Example 2: Interview Script**

Input:
```
Q1: Tell us about your journey
A: Well, it all started when I decided to take this big step. I mean, it wasn't easy, you know? There were so many challenges along the way. But I kept pushing forward because I believed in what I was doing. I really did.

Q2: What was the biggest obstacle?
A: Oh, definitely the weather. When you're trying to move your entire life and it starts pouring rain, everything becomes ten times harder. Ten times! You have to rethink everything.
```

Output:
```json
{
  "condensed_text": "Q1: Tell us about your journey\nA: I decided to take this big step despite many challenges, pushing forward because I believed in it.\n\nQ2: What was the biggest obstacle?\nA: The weather. Moving in pouring rain made everything ten times harder - had to rethink everything."
}
```

**Example 3: Unstructured/Vague Script (Common!)**

Input:
```
This is video of moving out of the home to a hostel shot on S23 it contains videos regarding the travel videos at home hostel and some moments this is the proposed script

Scene one-- The home

I start in home explaining my entire journey of excitement and happiness and finally i
i show luggage transition to moving some clips from the car smooth drive, 
i go to the coordinator first near indoor space
then i go to the lift
then i go to the room show a tour of it go out with friends to eat food
back to the room at the night walk
final room setup

eat maggi and talk about some stuff
end the video with thanks
```

Output:
```json
{
  "condensed_text": "Moving Out - Home to Hostel (Shot on S23)\n\nScene One: The Home\nI start at home, excited and happy about this journey. Show my packed luggage.\n\nTransition: Car clips during the smooth drive to the hostel.\n\nScene Two: Arrival\nMeet the coordinator near the indoor space. Take the lift up. Room tour showing the space.\n\nScene Three: First Day\nGo out with friends to eat. Return for a night walk. Final room setup.\n\nScene Four: Settling In\nCook maggi and reflect on the experience. End with thanks to viewers."
}
```

Output your JSON response now."""
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON from LLM response."""
        # Clean up response
        cleaned = response.strip()
        
        # Remove markdown code blocks
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1]
        if "```" in cleaned:
            cleaned = cleaned.split("```")[0]
        
        # Find JSON boundaries
        start_idx = cleaned.find("{")
        end_idx = cleaned.rfind("}") + 1
        
        if start_idx == -1 or end_idx == 0:
            raise ValueError("No JSON found in LLM response")
        
        json_str = cleaned[start_idx:end_idx]
        
        return json.loads(json_str)
    
    def _fallback_processing(self, raw_script: str) -> Dict[str, Any]:
        """Fallback to basic processing if LLM fails."""
        logger.warning("Using fallback rule-based processing")
        
        # Basic sentence extraction
        sentences = re.split(r'[.!?]+', raw_script)
        sentences = [s.strip() for s in sentences if s.strip() and len(s) > 20]
        
        # Take first 40% of sentences as condensed version
        target_count = max(1, int(len(sentences) * 0.4))
        condensed_text = ". ".join(sentences[:target_count]) + "."
        
        return {
            "original_length": len(raw_script),
            "condensed_text": condensed_text,
            "source_file": str(self.config.script_path),
            "_meta": {
                "model": "fallback",
                "processing_step": "script"
            }
        }

