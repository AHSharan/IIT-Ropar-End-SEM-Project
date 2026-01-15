"""
Step 4c: LLM Video Summarizer using DeepSeek-R1 via NVIDIA API

Takes Step 4b compressed files (or Step 4 merged files) and generates:
1. Ultra-compressed video summaries (~2-3 KB)
2. A-roll/B-roll classification for each segment
3. Conflict resolution between visual and audio
4. Best-guess narrative for the entire video

Uses DeepSeek-R1 for excellent reasoning capabilities via NVIDIA API.

NOTE: We use the 'openai' library because NVIDIA's API is OpenAI-compatible.
This is NOT OpenAI's API - it's NVIDIA's hosting of open-source models.
"""

import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Any, Optional

from openai import OpenAI  # NVIDIA API is OpenAI-compatible
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
from rich.console import Console

from config import PipelineConfig

logger = logging.getLogger(__name__)


class Step4cLLMSummarizer:
    """LLM-based video summarizer using DeepSeek-R1 via NVIDIA API."""
    
    # Default NVIDIA API settings
    DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
    DEFAULT_MODEL = "deepseek-ai/deepseek-r1"
    
    def __init__(
        self,
        config: PipelineConfig,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None
    ):
        """
        Initialize the LLM summarizer.
        
        Args:
            config: Pipeline configuration
            api_key: NVIDIA API key (required via env var NVIDIA_API_KEY)
            model: LLM model to use
            base_url: API base URL
        """
        self.config = config
        
        # API configuration - require env var
        self.api_key = api_key or os.getenv("NVIDIA_API_KEY")
        if not self.api_key:
            raise ValueError("NVIDIA_API_KEY environment variable required")
        
        self.model = model or self.DEFAULT_MODEL
        self.base_url = base_url or self.DEFAULT_BASE_URL
        
        # Initialize OpenAI-compatible client for NVIDIA API
        self.client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key
        )
        
        # Output folder
        self.output_folder = config.output_folder / "llm_summaries"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize Rich console for better output
        self.console = Console()
        
        # Display model information
        logger.info(f"[LLM Model] {self.model}")
        if self.base_url == self.DEFAULT_BASE_URL:
            logger.info(f"[Provider] NVIDIA AI Endpoints")
        else:
            logger.info(f"[Provider] Custom: {self.base_url}")
        
        # Load the prompt template
        self.prompt_template = self._load_prompt_template()
        
        logger.info(f"Step 4c: LLM Summarizer initialized")
        logger.info(f"  Model: {self.model}")
        logger.info(f"  Output: {self.output_folder}")
    
    def _load_prompt_template(self) -> str:
        """Load the video auditor prompt template."""
        prompt_path = Path(__file__).parent / "prompts" / "step4c_video_auditor_prompt.md"
        
        if prompt_path.exists():
            with open(prompt_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract just the system prompt (before INPUT DATA section)
            parts = content.split("## INPUT DATA")
            if parts:
                return parts[0].strip()
            return content
        else:
            logger.warning(f"Prompt template not found: {prompt_path}")
            return self._get_default_prompt()
    
    def _get_default_prompt(self) -> str:
        """Return a minimal default prompt if file not found."""
        return """You are a Video Sequencing Analyzer. Analyze the video metadata and generate a JSON response with:
1. video_id, duration, primary_roll_type (a-roll/b-roll/mixed)
2. content_type: talking-head|action|object-focus|scene-setting|transition
3. narrative_summary: 2-3 sentence story
4. speech_summary: Direct quotes or description
5. keywords: Array of 5-8 searchable terms
6. visual_keywords: Only visible objects/people/locations
7. emotional_tone, pacing, quality_score (0.0-1.0)
8. has_usable_speech, speech_confidence (0.0-1.0)
9. technical_issues: Array of problems
10. sequencing_recommendation: {best_position, reason, pairs_well_with, avoid_after}

Output ONLY valid JSON. Start with { and end with }."""
    
    def process(self, use_compressed: bool = True) -> Dict[str, Any]:
        """
        Process all videos to generate LLM summaries.
        
        Args:
            use_compressed: If True, use Step 4b compressed files. 
                           If False, use Step 4 merged files.
        
        Returns:
            Summary dictionary with processing results
        """
        logger.info("=" * 60)
        logger.info("STEP 4c: LLM VIDEO SUMMARIZATION")
        logger.info("=" * 60)
        
        # Determine input folder
        if use_compressed:
            input_folder = self.config.output_folder / "compressed_metadata"
            file_pattern = "*_compressed.json"
        else:
            input_folder = self.config.final_metadata_folder
            file_pattern = "*_merged.json"
        
        if not input_folder.exists():
            raise FileNotFoundError(f"Input folder not found: {input_folder}")
        
        input_files = list(input_folder.glob(file_pattern))
        
        if not input_files:
            raise FileNotFoundError(f"No files found matching {file_pattern} in {input_folder}")
        
        logger.info(f"Found {len(input_files)} files to process")
        logger.info(f"Input: {input_folder}")
        logger.info(f"Output: {self.output_folder}")
        
        results = {
            "total_files": len(input_files),
            "successful": 0,
            "failed": 0,
            "output_files": [],
            "errors": []
        }
        
        # Process with Rich progress bar
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(complete_style="green", finished_style="bold green"),
            TaskProgressColumn(),
            TextColumn("•"),
            TimeElapsedColumn(),
            console=self.console
        ) as progress:
            
            main_task = progress.add_task(
                f"[cyan]Processing {len(input_files)} video(s)...",
                total=len(input_files)
            )
            
            for input_file in input_files:
                video_id = input_file.stem.replace("_compressed", "").replace("_merged", "")
                
                # Update task description
                progress.update(main_task, description=f"[cyan]Processing: {video_id[:30]}...")
                
                try:
                    # Load input data
                    with open(input_file, 'r', encoding='utf-8') as f:
                        video_data = json.load(f)
                    
                    # Generate LLM summary (with nested progress)
                    summary = self._generate_summary(video_data, video_id, progress)
                    
                    if summary:
                        # Save output
                        output_file = self.output_folder / f"{video_id}_summary.json"
                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(summary, f, indent=2, ensure_ascii=False)
                        
                        file_size_kb = output_file.stat().st_size / 1024
                        self.console.print(f"[green]✓[/green] {video_id[:40]}: {file_size_kb:.1f} KB")
                        
                        results["successful"] += 1
                        results["output_files"].append(str(output_file))
                    else:
                        results["failed"] += 1
                        results["errors"].append(f"{video_id}: Empty response from LLM")
                        self.console.print(f"[red]✗[/red] {video_id}: Empty response")
                        
                except Exception as e:
                    self.console.print(f"[red]✗[/red] {video_id}: {str(e)[:80]}")
                    results["failed"] += 1
                    results["errors"].append(f"{video_id}: {str(e)}")
                
                # Update progress
                progress.advance(main_task)
        
        # Save processing summary
        summary_file = self.output_folder / "step4c_summary.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2)
        
        logger.info(f"\n{'=' * 60}")
        logger.info(f"Step 4c Complete: {results['successful']}/{results['total_files']} videos summarized")
        logger.info(f"{'=' * 60}")
        
        return results
    
    def _generate_summary(
        self, 
        video_data: Dict[str, Any], 
        video_id: str,
        progress: Optional[Progress] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Generate LLM summary for a single video.
        
        Args:
            video_data: Video metadata (compressed or merged)
            video_id: Video identifier
            progress: Optional Rich Progress object for nested progress tracking
            
        Returns:
            LLM-generated summary dictionary
        """
        # Prepare input for LLM
        llm_input = self._prepare_llm_input(video_data)
        
        # Build the full prompt
        user_message = f"""Analyze this video metadata and generate a JSON summary following the exact structure specified.

VIDEO METADATA:
```json
{json.dumps(llm_input, indent=2, ensure_ascii=False)}
```

Generate the analysis JSON now. Start with {{ and end with }}."""

        # Create a sub-task for API streaming if progress bar available
        stream_task = None
        if progress:
            stream_task = progress.add_task(
                f"[yellow]  → API streaming...",
                total=None  # Indeterminate progress
            )
        
        try:
            # Call the NVIDIA API with streaming
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.prompt_template},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.6,
                top_p=0.7,
                max_tokens=4096,
                stream=True
            )
            
            # Collect streamed response
            full_response = ""
            reasoning_content = ""
            chunk_count = 0
            
            for chunk in completion:
                chunk_count += 1
                
                # Capture reasoning (DeepSeek-R1 specific)
                reasoning = getattr(chunk.choices[0].delta, "reasoning_content", None)
                if reasoning:
                    reasoning_content += reasoning
                
                # Capture main content
                if chunk.choices[0].delta.content is not None:
                    full_response += chunk.choices[0].delta.content
                
                # Update progress every 10 chunks
                if stream_task and chunk_count % 10 == 0:
                    progress.update(
                        stream_task, 
                        description=f"[yellow]  → Received {len(full_response)} chars..."
                    )
            
            # Complete the stream task
            if stream_task:
                progress.update(
                    stream_task,
                    description=f"[green]  → Completed ({len(full_response)} chars)",
                    completed=True
                )
                progress.remove_task(stream_task)
            
            # Parse JSON from response
            summary = self._parse_llm_response(full_response, video_id)
            
            if summary:
                # Add metadata
                summary["_meta"] = {
                    "video_id": video_id,
                    "model": self.model,
                    "source_file": video_data.get("video_path", "unknown"),
                    "processing_step": "4c",
                    "has_reasoning": len(reasoning_content) > 0
                }
                
                # Optionally store reasoning for debugging
                if reasoning_content:
                    summary["_reasoning"] = reasoning_content[:1000] + "..." if len(reasoning_content) > 1000 else reasoning_content
            
            return summary
            
        except Exception as e:
            logger.error(f"  ✗ API call failed: {e}")
            raise
    
    def _prepare_llm_input(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare video data for LLM input (minimize tokens while preserving essential info).
        """
        # Check if this is compressed or merged format
        is_compressed = "visual_segments" in video_data
        
        if is_compressed:
            # Already compressed - use directly
            return {
                "video_id": video_data.get("video_id"),
                "duration": video_data.get("metadata", {}).get("duration", 0),
                "resolution": video_data.get("metadata", {}).get("resolution", "unknown"),
                "language": video_data.get("language", "en"),
                "speech_timeline": video_data.get("speech_timeline", []),
                "visual_segments": video_data.get("visual_segments", [])
            }
        else:
            # Merged format - extract essential info
            timeline = video_data.get("timeline", [])
            
            # Build speech timeline from transcription
            speech_timeline = []
            for segment in video_data.get("full_transcription", {}).get("segments", []):
                speech_timeline.append({
                    "start": segment.get("start"),
                    "end": segment.get("end"),
                    "text": segment.get("text")
                })
            
            # Build visual segments (condensed)
            visual_segments = []
            for entry in timeline:
                visual_segments.append({
                    "timestamp": entry.get("timestamp"),
                    "description": entry.get("visual", {}).get("description", ""),
                    "people": entry.get("visual", {}).get("people", {}),
                    "scene": entry.get("visual", {}).get("scene", {}),
                    "has_speech": entry.get("has_speech", False)
                })
            
            return {
                "video_id": video_data.get("video_id"),
                "duration": video_data.get("metadata", {}).get("duration", 0),
                "resolution": video_data.get("metadata", {}).get("resolution", "unknown"),
                "language": video_data.get("language", "en"),
                "speech_timeline": speech_timeline,
                "visual_segments": visual_segments
            }
    
    def _parse_llm_response(self, response: str, video_id: str) -> Optional[Dict[str, Any]]:
        """
        Parse JSON from LLM response.
        
        Handles common issues:
        - Markdown code blocks
        - Extra text before/after JSON
        - Invalid JSON
        """
        # Clean up response
        cleaned = response.strip()
        
        # Remove markdown code blocks if present
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1]
        if "```" in cleaned:
            cleaned = cleaned.split("```")[0]
        
        # Find JSON boundaries
        start_idx = cleaned.find("{")
        end_idx = cleaned.rfind("}") + 1
        
        if start_idx == -1 or end_idx == 0:
            logger.error(f"  ✗ No JSON found in response for {video_id}")
            return None
        
        json_str = cleaned[start_idx:end_idx]
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"  ✗ Invalid JSON for {video_id}: {e}")
            logger.debug(f"  Raw response: {json_str[:500]}...")
            
            # Try to salvage partial JSON
            return self._salvage_partial_json(json_str, video_id)
    
    def _salvage_partial_json(self, json_str: str, video_id: str) -> Optional[Dict[str, Any]]:
        """Attempt to fix common JSON issues."""
        try:
            # Try removing trailing commas
            import re
            fixed = re.sub(r',\s*}', '}', json_str)
            fixed = re.sub(r',\s*]', ']', fixed)
            return json.loads(fixed)
        except:
            pass
        
        # Return a minimal error structure
        return {
            "error": "Failed to parse LLM response",
            "video_id": video_id,
            "raw_response_preview": json_str[:500]
        }


def process_single_video(
    video_path: Path,
    api_key: str,
    output_folder: Path,
    model: str = "deepseek-ai/deepseek-r1"
) -> Optional[Dict[str, Any]]:
    """
    Standalone function to process a single video file.
    
    Args:
        video_path: Path to merged or compressed JSON file
        api_key: NVIDIA API key
        output_folder: Where to save the summary
        model: LLM model to use
        
    Returns:
        Summary dictionary or None on failure
    """
    from config import Config
    
    config = Config.get()
    summarizer = Step4cLLMSummarizer(
        config=config,
        api_key=api_key,
        model=model
    )
    
    with open(video_path, 'r', encoding='utf-8') as f:
        video_data = json.load(f)
    
    video_id = video_path.stem.replace("_compressed", "").replace("_merged", "")
    return summarizer._generate_summary(video_data, video_id)
