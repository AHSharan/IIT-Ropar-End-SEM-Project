"""Main CLI entry point for Semantic Montage Engine."""

import sys
from pathlib import Path
import click
from rich.console import Console
from rich.panel import Panel

from config import Config, PipelineConfig, WhisperConfig
from utils import setup_logger, validate_disk_space, get_disk_usage_summary
from pipeline import Step1Ingestion, Step2Transcription

console = Console()


@click.command()
@click.option(
    '--input', '-i',
    'input_folder',
    required=True,
    type=click.Path(exists=True, file_okay=False, dir_okay=True, path_type=Path),
    help='Input folder containing video files'
)
@click.option(
    '--script', '-s',
    'script_path',
    type=click.Path(exists=True, file_okay=True, dir_okay=False, path_type=Path),
    help='Optional script file path'
)
@click.option(
    '--output', '-o',
    'output_folder',
    type=click.Path(file_okay=False, dir_okay=True, path_type=Path),
    help='Output folder (defaults to input_folder/.AiEditor/)'
)
@click.option(
    '--project-name',
    default='AiEditor',
    help='Project name for output folder (default: AiEditor)'
)
@click.option(
    '--step',
    type=click.IntRange(1, 2),
    help='Run specific step only (1 or 2). If not specified, runs all steps.'
)
@click.option(
    '--whisper-model',
    type=click.Choice(['tiny', 'base', 'small', 'medium', 'large'], case_sensitive=False),
    default='base',
    help='Whisper model size'
)
@click.option(
    '--device',
    type=click.Choice(['cuda', 'cpu'], case_sensitive=False),
    default='cuda',
    help='Device to run Whisper on'
)
@click.option(
    '--language',
    help='Language code for Whisper (e.g., en, es, fr). Auto-detect if not specified.'
)
@click.option(
    '--overwrite',
    is_flag=True,
    help='Overwrite existing output files'
)
@click.option(
    '--verbose', '-v',
    is_flag=True,
    help='Enable verbose logging'
)
def main(
    input_folder: Path,
    script_path: Path,
    output_folder: Path,
    project_name: str,
    step: int,
    whisper_model: str,
    device: str,
    language: str,
    overwrite: bool,
    verbose: bool
):
    """
    Semantic Montage Engine - AI-Driven Video Automation Pipeline
    
    Phase One: Ingestion and Data Processing (Steps 1-2)
    
    \b
    Examples:
        # Run full pipeline (Steps 1 & 2)
        python src/main.py --input ./videos --script ./script.txt
        
        # Run only Step 1
        python src/main.py --input ./videos --step 1
        
        # Use specific Whisper model
        python src/main.py --input ./videos --whisper-model medium --device cuda
    """
    # Setup logging
    log_level = 10 if verbose else 20  # DEBUG if verbose, else INFO
    logger = setup_logger(level=log_level)
    
    # Display banner
    _display_banner()
    
    try:
        # Initialize configuration
        whisper_config = WhisperConfig(
            model_size=whisper_model,
            device=device,
            language=language
        )
        
        pipeline_config = PipelineConfig(
            input_folder=input_folder,
            script_path=script_path,
            output_folder=output_folder,
            project_name=project_name,
            whisper_config=whisper_config,
            overwrite=overwrite
        )
        
        Config.set(pipeline_config)
        
        # Validate disk space (production safety check)
        validate_disk_space(pipeline_config.input_folder)
        
        # Display configuration
        _display_config(pipeline_config)
        
        # Run pipeline
        step1_results = None
        step2_results = None
        
        if step is None or step == 1:
            step1 = Step1Ingestion()
            step1_results = step1.run()
        
        if step is None or step == 2:
            step2 = Step2Transcription()
            step2_results = step2.run(step1_results)
        
        # Display completion message
        _display_completion(step, step1_results, step2_results)
        
        # Show disk usage summary
        _display_disk_usage(pipeline_config)
        
    except Exception as e:
        logger.error(f"\n❌ Error: {e}", exc_info=verbose)
        sys.exit(1)


def _display_banner():
    """Display application banner."""
    banner = """
[bold cyan]╔═══════════════════════════════════════════════════════════╗
║     SEMANTIC MONTAGE ENGINE                               ║
║     AI-Driven Video Automation Pipeline                   ║
╚═══════════════════════════════════════════════════════════╝[/bold cyan]
    """
    console.print(banner)


def _display_config(config: PipelineConfig):
    """Display pipeline configuration."""
    config_text = f"""
[bold]Project Name:[/bold] {config.project_name}
[bold]Input Folder:[/bold] {config.input_folder}
[bold]Output Folder:[/bold] {config.output_folder}
  ├─ Audio: {config.audio_folder.name}/
  ├─ Transcriptions: {config.transcription_folder.name}/
  └─ Metadata: {config.metadata_folder.name}/
[bold]Script:[/bold] {config.script_path if config.script_path else 'Not provided'}
[bold]Whisper Model:[/bold] {config.whisper_config.model_size}
[bold]Device:[/bold] {config.whisper_config.device}
[bold]Language:[/bold] {config.whisper_config.language if config.whisper_config.language else 'Auto-detect'}
[bold]Overwrite:[/bold] {config.overwrite}
    """
    console.print(Panel(config_text.strip(), title="[bold]Configuration[/bold]", border_style="blue"))


def _display_completion(step: int, step1_results: dict, step2_results: dict):
    """Display completion message."""
    console.print("\n" + "=" * 60)
    console.print("[bold green]✓ PIPELINE COMPLETED SUCCESSFULLY[/bold green]")
    console.print("=" * 60)
    
    if step is None or step == 1:
        if step1_results:
            console.print(f"\n[cyan]Step 1:[/cyan] Processed {len(step1_results)} videos")
            console.print("  - Extracted audio to .wav files")
            console.print("  - Generated unique file_id for each video")
    
    if step is None or step == 2:
        if step2_results:
            console.print(f"\n[cyan]Step 2:[/cyan] Transcribed {len(step2_results)} audio files")
            console.print("  - Generated word-level timestamps")
            console.print("  - Created JSON metadata files")
    
    console.print("\n[bold]Next Steps:[/bold]")
    console.print("  - Step 3: Visual tagging using CLIP (Coming soon)")
    console.print("  - Step 4: Metadata finalization (Coming soon)")
    console.print()


def _display_disk_usage(config: PipelineConfig):
    """Display disk usage summary."""
    usage = get_disk_usage_summary(config.output_folder)
    
    if usage:
        console.print("\n[bold cyan]💾 Disk Usage:[/bold cyan]")
        if 'audio' in usage:
            console.print(f"  Audio files: {usage['audio']}")
        if 'transcriptions' in usage:
            console.print(f"  Transcriptions: {usage['transcriptions']}")
        if 'metadata' in usage:
            console.print(f"  Metadata: {usage['metadata']}")
        if 'total' in usage:
            console.print(f"  [bold]Total: {usage['total']}[/bold]")
        console.print(f"\n  📁 Location: {config.output_folder}")
        console.print()


if __name__ == '__main__':
    main()
