"""Main CLI entry point for Semantic Montage Engine."""

import sys
from pathlib import Path
import click
from rich.console import Console
from rich.panel import Panel

from config import Config, PipelineConfig, WhisperConfig, LLMConfig
from utils import setup_logger, validate_disk_space, get_disk_usage_summary
from pipeline import Step1Ingestion, Step2Transcription
from pipeline.step3_visual_tagging import Step3VisualTagging
from pipeline.step4_merger import Step4Merger
from pipeline.step4b_compressor import Step4bCompressor
from pipeline.step4c_llm_summarizer import Step4cLLMSummarizer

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
    type=click.Choice(['1', '2', '3', '4', '4b', '4c', '4d', '4e', '5a', '5b', 'script'], case_sensitive=False),
    help='Run specific step only (1, 2, 3, 4, 4b, 4c, 4d, 4e, 5a, 5b, script). If not specified, runs all steps.'
)
@click.option(
    '--phase',
    type=click.Choice(['all', '3a', '3b'], case_sensitive=False),
    default='all',
    help='For Step 3: "3a" (extract frames only), "3b" (VLM analysis only), or "all" (both). Default: all'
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
    '--language-pool',
    help='Comma-separated language codes to consider (e.g., en,hi,te). Default: en,hi,te'
)
@click.option(
    '--vision-model',
    type=click.Choice(['qwen2vl', 'nvidia'], case_sensitive=False),
    default='qwen2vl',
    help='Vision model for Step 3: "qwen2vl" (local GPU) or "nvidia" (API). Default: qwen2vl'
)
@click.option(
    '--nvidia-api-key',
    envvar='NVIDIA_API_KEY',
    help='NVIDIA API key (required for --vision-model nvidia or --step 4c). Can also set NVIDIA_API_KEY env var.'
)
@click.option(
    '--llm-model',
    type=click.Choice(['deepseek-ai/deepseek-r1', 'nvidia/llama-3.1-nemotron-70b-instruct'], case_sensitive=False),
    default='deepseek-ai/deepseek-r1',
    help='LLM model for Step 4c and script processing. Default: deepseek-ai/deepseek-r1'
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
    phase: str,
    whisper_model: str,
    device: str,
    language: str,
    language_pool: str,
    vision_model: str,
    nvidia_api_key: str,
    llm_model: str,
    overwrite: bool,
    verbose: bool,
):
    """
    Semantic Montage Engine - AI-Driven Video Automation Pipeline
    
    Phase One: Ingestion and Data Processing (Steps 1-4)
    
    \b
    Examples:
        # Run full pipeline (Steps 1-4)
        python run.py --input ./videos
        
        # Run only Step 1
        python run.py --input ./videos --step 1
        
        # Run Step 3 with separate phases
        python run.py --input ./videos --step 3 --phase 3a  # Extract frames only
        python run.py --input ./videos --step 3 --phase 3b  # VLM analysis only (requires frames from 3a)
        
        # Use specific Whisper model
        python run.py --input ./videos --whisper-model medium --device cuda
    """
    # Setup logging
    log_level = 10 if verbose else 20  # DEBUG if verbose, else INFO
    logger = setup_logger(level=log_level)
    
    # Set root logger level to propagate to all module loggers
    import logging
    logging.getLogger().setLevel(log_level)
    
    # Display banner
    _display_banner()
    
    try:
        # Validate NVIDIA API key if using NVIDIA model
        if vision_model == 'nvidia' and not nvidia_api_key:
            raise ValueError(
                "NVIDIA API key is required when using --vision-model nvidia. "
                "Provide it via --nvidia-api-key option."
            )
        
        # Parse language pool
        lang_pool = None
        if language_pool:
            lang_pool = [lang.strip() for lang in language_pool.split(',')]
        
        # Initialize configuration
        whisper_config = WhisperConfig(
            model_size=whisper_model,
            device=device,
            language=language,
            language_pool=lang_pool if lang_pool else ["en", "hi", "te"]
        )
        
        from config import VisionModelConfig
        vision_config = VisionModelConfig(
            model_type=vision_model,
            nvidia_api_key=nvidia_api_key
        )
        
        pipeline_config = PipelineConfig(
            input_folder=input_folder,
            script_path=script_path,
            output_folder=output_folder,
            project_name=project_name,
            whisper_config=whisper_config,
            vision_config=vision_config,
            overwrite=overwrite
        )
        
        Config.set(pipeline_config)
        
        # Validate disk space (production safety check)
        validate_disk_space(pipeline_config.input_folder)
        
        # Display configuration
        _display_config(pipeline_config)
        
        # Handle script-only processing
        if step == 'script':
            if not pipeline_config.script_path:
                logger.error("--script path is required for script processing")
                sys.exit(1)
            
            logger.info("Running Script Processing only")
            from pipeline import ScriptProcessor
            script_processor = ScriptProcessor(
                config=pipeline_config,
                api_key=nvidia_api_key,
                model=llm_model if llm_model else 'deepseek-ai/deepseek-r1'
            )
            script_data = script_processor.process()
            logger.info("✓ Script processing complete")
            sys.exit(0)
        
        # Process script file if provided (runs before video processing)
        script_data = None
        if pipeline_config.script_path:
            logger.info("Processing script file...")
            from pipeline import ScriptProcessor
            script_processor = ScriptProcessor(
                config=pipeline_config,
                api_key=nvidia_api_key
            )
            script_data = script_processor.process()
        
        # Run pipeline
        step1_results = None
        step2_results = None
        step3_results = None
        
        if step is None or step == '1':
            step1 = Step1Ingestion()
            step1_results = step1.run()
        
        if step is None or step == '2':
            # Load step1 results if running step 2 standalone
            if step == '2' and step1_results is None:
                step1_summary_path = pipeline_config.metadata_folder / "step1_summary.json"
                if step1_summary_path.exists():
                    import json
                    with open(step1_summary_path, 'r', encoding='utf-8') as f:
                        step1_data = json.load(f)
                        step1_results = step1_data.get('results', {})
                    logger.info(f"Loaded Step 1 results from: {step1_summary_path}")
            
            step2 = Step2Transcription()
            step2_results = step2.run(step1_results)
        
        if step is None or step == '3':
            # Load step1 results if running step 3 standalone
            if step == '3' and step1_results is None:
                step1_summary_path = pipeline_config.metadata_folder / "step1_summary.json"
                if step1_summary_path.exists():
                    import json
                    with open(step1_summary_path, 'r', encoding='utf-8') as f:
                        step1_data = json.load(f)
                        step1_results = step1_data
                    logger.info(f"Loaded Step 1 results from: {step1_summary_path}")
            
            step3 = Step3VisualTagging(pipeline_config)
            step3_results = step3.process(step1_results, phase=phase)
        
        if step is None or step == '4':
            # Load step1 results if running step 4 standalone
            if step == '4' and step1_results is None:
                step1_summary_path = pipeline_config.metadata_folder / "step1_summary.json"
                if step1_summary_path.exists():
                    import json
                    with open(step1_summary_path, 'r', encoding='utf-8') as f:
                        step1_data = json.load(f)
                        step1_results = step1_data.get('results', {})
                    logger.info(f"Loaded Step 1 results from: {step1_summary_path}")
            
            if step1_results:
                # Extract video paths from step1 results
                video_paths = [Path(item['video_path']) for item in step1_results.values() if 'video_path' in item]
                if video_paths:
                    logger.info(f"Processing {len(video_paths)} videos for Step 4 merger")
                    step4 = Step4Merger(pipeline_config)
                    step4_results = step4.process(video_paths)
                else:
                    logger.warning("No video paths found in Step 1 results, skipping Step 4")
                    step4_results = None
            else:
                logger.warning("Step 1 results not available, skipping Step 4")
                step4_results = None
        
        if step == '4b':
            # Step 4b: Compress merged timelines for LLM processing
            logger.info("Running Step 4b: Timeline Compression")
            
            merged_dir = pipeline_config.output_folder / "final_metadata"
            compressed_dir = pipeline_config.output_folder / "compressed_metadata"
            
            if not merged_dir.exists():
                logger.error(f"Step 4 merged files not found in: {merged_dir}")
                logger.error("Please run Step 4 first to create merged timelines")
                sys.exit(1)
            
            step4b = Step4bCompressor(config=pipeline_config)
            compression_stats = step4b.process_batch(merged_dir, compressed_dir)
            
            logger.info(f"✓ Step 4b completed: {compression_stats['processed']} files compressed")
        
        if step == '4c':
            # Step 4c: LLM Video Summarization using DeepSeek-R1
            logger.info("Running Step 4c: LLM Video Summarization")
            
            # Map model choice to full model name
            llm_model_map = {
                'deepseek-r1': 'deepseek-ai/deepseek-r1',
                'gpt-oss-120b': 'openai/gpt-oss-120b',
                'nemotron-49b': 'nvidia/llama-3.3-nemotron-super-49b-v1.5'
            }
            full_model_name = llm_model_map.get(llm_model, 'deepseek-ai/deepseek-r1')
            
            logger.info(f"  Model: {full_model_name}")
            if nvidia_api_key:
                logger.info(f"  API Key: Provided via CLI/environment")
            else:
                logger.info(f"  API Key: Using default embedded key")
            
            # Check for input files (prefer compressed, fallback to merged)
            compressed_dir = pipeline_config.output_folder / "compressed_metadata"
            merged_dir = pipeline_config.output_folder / "final_metadata"
            
            use_compressed = compressed_dir.exists() and list(compressed_dir.glob("*.json"))
            
            if not use_compressed and not merged_dir.exists():
                logger.error("No input files found. Run Step 4 or Step 4b first.")
                sys.exit(1)
            
            if use_compressed:
                logger.info(f"  Input: compressed_metadata/ (Step 4b output)")
            else:
                logger.info(f"  Input: final_metadata/ (Step 4 output)")
            
            step4c = Step4cLLMSummarizer(
                config=pipeline_config,
                api_key=nvidia_api_key,
                model=full_model_name
            )
            step4c_results = step4c.process(use_compressed=use_compressed)
            
            logger.info(f"✓ Step 4c completed: {step4c_results['successful']}/{step4c_results['total_files']} videos summarized")
        
        if step == '4d':
            # Step 4d: Transcript Extraction (rule-based, no LLM)
            logger.info("Running Step 4d: Transcript Extraction")
            
            from pipeline import Step4dTranscriptExtractor
            
            # Check for input files
            if not pipeline_config.final_metadata_folder.exists():
                logger.error("No input files found. Run Step 4 first.")
                sys.exit(1)
            
            step4d = Step4dTranscriptExtractor(config=pipeline_config)
            step4d_results = step4d.process()
            
            logger.info(f"✓ Step 4d completed: {step4d_results['successful']}/{step4d_results['total_files']} transcripts extracted")
        
        if step == '4e':
            # Step 4e: Digest Creation (lightweight metadata for LLM)
            logger.info("Running Step 4e: Digest Creation")
            
            from pipeline import Step4eDigestCreator
            
            # Check for input files
            if not pipeline_config.final_metadata_folder.exists():
                logger.error("No input files found. Run Step 4 first.")
                sys.exit(1)
            
            step4e = Step4eDigestCreator(config=pipeline_config)
            step4e_results = step4e.process()
            
            logger.info(f"✓ Step 4e completed: {step4e_results['successful']}/{step4e_results['total']} digests created ({(1 - step4e_results['total_output_size'] / step4e_results['total_input_size']) * 100:.1f}% compression)")
        
        if step == '5a':
            # Step 5a: Video Sequencing (LLM-based EDL generation)
            logger.info("Running Step 5a: Video Sequencing")
            
            from pipeline import Step5aVideoSequencer
            
            # Check for input files
            llm_summaries_folder = pipeline_config.output_folder / "llm_summaries"
            if not llm_summaries_folder.exists() or not list(llm_summaries_folder.glob("*_summary.json")):
                logger.error("No video summaries found. Run Step 4c first.")
                sys.exit(1)
            
            step5a = Step5aVideoSequencer(
                config=pipeline_config,
                api_key=nvidia_api_key,
                model=llm_model if llm_model else 'deepseek-ai/deepseek-r1'
            )
            step5a_results = step5a.process()
            
            if step5a_results:
                logger.info(f"✓ Step 5a completed: {len(step5a_results.get('sequence', []))} videos sequenced")
            else:
                logger.error("✗ Step 5a failed")
                sys.exit(1)
        
        if step == '5b':
            # Step 5b: XML Generation (rule-based, frame-accurate)
            logger.info("Running Step 5b: XML Generation")
            
            from pipeline import Step5bXMLGenerator
            
            # Check for input files
            edl_folder = pipeline_config.output_folder / "edl"
            edl_file = edl_folder / "edit_decision_list.json"
            if not edl_file.exists():
                logger.error("No EDL found. Run Step 5a first.")
                sys.exit(1)
            
            step5b = Step5bXMLGenerator(config=pipeline_config)
            step5b_results = step5b.process()
            
            if step5b_results.get('success'):
                logger.info(f"✓ Step 5b completed: {step5b_results['output_file']}")
            else:
                logger.error("✗ Step 5b failed")
                sys.exit(1)
        
        # Display completion message
        _display_completion(step, step1_results, step2_results, step3_results)
        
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
    lang_pool_display = ', '.join(config.whisper_config.language_pool)
    config_text = f"""
[bold]Project Name:[/bold] {config.project_name}
[bold]Input Folder:[/bold] {config.input_folder}
[bold]Output Folder:[/bold] {config.output_folder}
  ├─ Audio: {config.audio_folder.name}/
  ├─ Transcriptions: {config.transcription_folder.name}/
  ├─ Visual Tags: {config.visual_tags_folder.name}/
  ├─ Final Metadata: {config.final_metadata_folder.name}/
  └─ Metadata: {config.metadata_folder.name}/
[bold]Script:[/bold] {config.script_path if config.script_path else 'Not provided'}
[bold]Whisper Model:[/bold] {config.whisper_config.model_size}
[bold]Device:[/bold] {config.whisper_config.device}
[bold]Language:[/bold] {config.whisper_config.language if config.whisper_config.language else 'Auto-detect'}
[bold]Language Pool:[/bold] {lang_pool_display}
[bold]Vision Model:[/bold] {config.vision_config.model_type}
[bold]Overwrite:[/bold] {config.overwrite}
    """
    console.print(Panel(config_text.strip(), title="[bold]Configuration[/bold]", border_style="blue"))


def _display_completion(step: int, step1_results: dict, step2_results: dict, step3_results: dict = None):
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
    
    if step is None or step == 3:
        if step3_results:
            success_count = step3_results.get('successful', 0)
            total_count = step3_results.get('total_videos', 0)
            console.print(f"\n[cyan]Step 3:[/cyan] Analyzed {success_count}/{total_count} videos")
            console.print("  - Extracted keyframes with scene detection")
            console.print("  - Generated CLIP visual tags")
            console.print("  - Created timeline-based metadata")
    
    console.print("\n[bold]Next Steps:[/bold]")
    if step == 1:
        console.print("  - Run Step 2: python run.py --input <path> --step 2")
    elif step == 2:
        console.print("  - Run Step 3: python run.py --input <path> --step 3")
    elif step == 3:
        console.print("  - Step 4: Merge audio + visual metadata (Coming soon)")
        console.print("  - Step 6: LLM classification (Coming soon)")
    else:
        console.print("  - Step 4: Metadata finalization (Coming soon)")
        console.print("  - Step 6: LLM A-roll/B-roll classification (Coming soon)")
    console.print()


def _display_disk_usage(config: PipelineConfig):
    """Display disk usage summary."""
    usage = get_disk_usage_summary(config.output_folder)
    
    if usage:
        console.print("\n[bold cyan] Disk Usage:[/bold cyan]")
        if 'audio' in usage:
            console.print(f"  Audio files: {usage['audio']}")
        if 'transcriptions' in usage:
            console.print(f"  Transcriptions: {usage['transcriptions']}")
        if 'metadata' in usage:
            console.print(f"  Metadata: {usage['metadata']}")
        if 'total' in usage:
            console.print(f"  [bold]Total: {usage['total']}[/bold]")
        console.print(f"\n Location: {config.output_folder}")
        console.print()


if __name__ == '__main__':
    main()
