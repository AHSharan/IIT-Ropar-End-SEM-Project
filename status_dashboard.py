#!/usr/bin/env python3
"""
Pipeline Observability Dashboard
Tracks the status of all videos through the AI video processing pipeline.
"""

import json
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

# ============================================================================
# CONFIGURATION
# ============================================================================

CONFIG = {
    "base_dir": r"E:\A_Sharan\Videos\I am MOving out\Video clipsss",
    "video_extensions": [".mp4", ".mov", ".avi"],
    "steps": {
        "metadata": ".AiEditor/metadata",
        "transcripts": ".AiEditor/transcriptions",
        "frames": ".AiEditor/temp_frames",
        "visual_tags": ".AiEditor/visual_tags",
        "timelines": ".AiEditor/timelines"
    }
}

console = Console()

# ============================================================================
# HELPER FUNCTIONS FOR EACH STEP
# ============================================================================

def check_source_video(video_path: Path) -> str:
    """Check if source video file exists."""
    return "✓" if video_path.exists() else "[red]✗[/red]"


def check_step_1_metadata(video_name: str, config: Dict) -> str:
    """Check if video is in Step 1 metadata summary."""
    base = Path(config["base_dir"])
    summary_file = base / config["steps"]["metadata"] / "step1_summary.json"
    
    if not summary_file.exists():
        return "[dim]○[/dim]"
    
    try:
        with open(summary_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Check if video_name is in the results
        if "results" in data and video_name in data["results"]:
            return "✓"
        return "[dim]○[/dim]"
    except:
        return "[dim]○[/dim]"


def check_step_2_audio(video_name: str, config: Dict) -> str:
    """Check for transcript JSON file."""
    base = Path(config["base_dir"])
    transcript_file = base / config["steps"]["transcripts"] / f"{video_name}_audio_transcription.json"
    return "✓" if transcript_file.exists() else "[dim]○[/dim]"


def check_step_3a_frames(video_name: str, config: Dict) -> str:
    """Check for extracted frames folder and count JPG files."""
    base = Path(config["base_dir"])
    frames_folder = base / config["steps"]["frames"] / video_name
    
    if not frames_folder.exists():
        return "[dim]○[/dim]"
    
    try:
        jpg_files = list(frames_folder.glob("*.jpg"))
        count = len(jpg_files)
        if count > 0:
            return f"✓ ({count})"
        else:
            return "[yellow]Empty[/yellow]"
    except PermissionError:
        return "[red]!PERM[/red]"


def check_step_3b_vlm(video_name: str, config: Dict) -> Tuple[str, bool]:
    """
    Check for VLM analysis JSON and validate it.
    Returns: (status_string, is_corrupt)
    """
    base = Path(config["base_dir"])
    vlm_file = base / config["steps"]["visual_tags"] / f"{video_name}.json"
    
    if not vlm_file.exists():
        return "[dim]○[/dim]", False
    
    # File exists - validate JSON
    try:
        with open(vlm_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Check for error key indicating corruption
        if "error" in data:
            return "[red]CORRUPT[/red]", True
        
        # Valid JSON
        return "✓", False
        
    except (json.JSONDecodeError, PermissionError, UnicodeDecodeError):
        return "[red]CORRUPT[/red]", True


def check_step_5_final(video_name: str, config: Dict) -> str:
    """Check for final timeline JSON file."""
    base = Path(config["base_dir"])
    timeline_file = base / config["steps"]["timelines"] / f"{video_name}_timeline.json"
    return "✓" if timeline_file.exists() else "[dim]○[/dim]"


# ============================================================================
# STATUS DETERMINATION
# ============================================================================

def determine_status(checks: Dict) -> Tuple[str, str]:
    """
    Determine overall status based on step checks.
    Returns: (status_text, status_color)
    """
    # Check for corruption first
    if checks["step_3b_corrupt"]:
        return "FAILED", "red"
    
    # Check if all steps done
    all_done = all([
        checks["source"] == "✓",
        checks["step_1"] == "✓",
        checks["step_2"] == "✓",
        "✓" in checks["step_3a"],
        checks["step_3b"] == "✓",
        checks["step_5"] == "✓"
    ])
    
    if all_done:
        return "DONE", "green"
    
    # Check if currently processing (3a done, 3b pending)
    if "✓" in checks["step_3a"] and checks["step_3b"] == "[dim]○[/dim]":
        return "PROCESSING", "yellow"
    
    # Check if Step 1 is missing (not started)
    if checks["step_1"] == "[dim]○[/dim]":
        return "PENDING", "dim"
    
    # Partial completion
    return "IN PROGRESS", "cyan"


# ============================================================================
# MAIN SCANNING LOGIC
# ============================================================================

def scan_pipeline(config: Dict) -> List[Dict]:
    """Scan the base directory and collect status for all videos."""
    base = Path(config["base_dir"])
    
    if not base.exists():
        console.print(f"[red]Error: Base directory not found: {base}[/red]")
        return []
    
    # Find all video files
    video_files = []
    for ext in config["video_extensions"]:
        video_files.extend(base.glob(f"*{ext}"))
    
    if not video_files:
        console.print(f"[yellow]No video files found in {base}[/yellow]")
        return []
    
    # Sort by name
    video_files.sort(key=lambda x: x.name)
    
    # Collect status for each video
    results = []
    
    for video_path in video_files:
        video_name = video_path.stem
        
        # Run all checks
        step_3b_status, step_3b_corrupt = check_step_3b_vlm(video_name, config)
        
        checks = {
            "source": check_source_video(video_path),
            "step_1": check_step_1_metadata(video_name, config),
            "step_2": check_step_2_audio(video_name, config),
            "step_3a": check_step_3a_frames(video_name, config),
            "step_3b": step_3b_status,
            "step_3b_corrupt": step_3b_corrupt,
            "step_5": check_step_5_final(video_name, config)
        }
        
        status_text, status_color = determine_status(checks)
        
        results.append({
            "name": video_name,
            "path": video_path,
            "checks": checks,
            "status": status_text,
            "status_color": status_color
        })
    
    return results


# ============================================================================
# DISPLAY DASHBOARD
# ============================================================================

def display_dashboard(results: List[Dict]):
    """Display the pipeline status dashboard using Rich table."""
    
    # Create table
    table = Table(
        title="🎬 Video Pipeline Status Dashboard",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan"
    )
    
    # Add columns
    table.add_column("Video Name", style="white", no_wrap=False, max_width=30)
    table.add_column("Source", justify="center", style="green")
    table.add_column("Step 1\nMeta", justify="center")
    table.add_column("Step 2\nAudio", justify="center")
    table.add_column("Step 3a\nFrames", justify="center")
    table.add_column("Step 3b\nVLM", justify="center")
    table.add_column("Step 5\nFinal", justify="center")
    table.add_column("Status", justify="center", style="bold")
    
    # Add rows
    for result in results:
        checks = result["checks"]
        status_color = result["status_color"]
        
        table.add_row(
            result["name"],
            checks["source"],
            checks["step_1"],
            checks["step_2"],
            checks["step_3a"],
            checks["step_3b"],
            checks["step_5"],
            f"[{status_color}]{result['status']}[/{status_color}]"
        )
    
    console.print(table)
    
    # Summary statistics
    total = len(results)
    completed = sum(1 for r in results if r["status"] == "DONE")
    failed = sum(1 for r in results if r["status"] == "FAILED")
    processing = sum(1 for r in results if r["status"] == "PROCESSING")
    pending = sum(1 for r in results if r["status"] == "PENDING")
    in_progress = sum(1 for r in results if r["status"] == "IN PROGRESS")
    
    summary = f"""
[bold]Summary:[/bold]
  • Total Videos: {total}
  • [green]Completed: {completed}[/green]
  • [red]Failed: {failed}[/red]
  • [yellow]Processing: {processing}[/yellow]
  • [cyan]In Progress: {in_progress}[/cyan]
  • [dim]Pending: {pending}[/dim]
    """
    
    console.print(Panel(summary.strip(), title="Pipeline Statistics", border_style="blue"))


# ============================================================================
# RESET FAILED VIDEOS
# ============================================================================

def reset_failed_videos(results: List[Dict], config: Dict):
    """Delete corrupt VLM files to allow re-processing."""
    
    failed_videos = [r for r in results if r["status"] == "FAILED"]
    
    if not failed_videos:
        console.print("[green]No failed videos to reset.[/green]")
        return
    
    # Show what will be deleted
    console.print(f"\n[yellow]Found {len(failed_videos)} failed video(s):[/yellow]")
    for video in failed_videos:
        console.print(f"  • {video['name']}")
    
    # Confirm
    console.print("\n[bold red]This will DELETE the corrupt VLM JSON files.[/bold red]")
    response = input("Are you sure you want to proceed? (yes/no): ").strip().lower()
    
    if response not in ["yes", "y"]:
        console.print("[yellow]Reset cancelled.[/yellow]")
        return
    
    # Delete files
    base = Path(config["base_dir"])
    deleted_count = 0
    
    for video in failed_videos:
        vlm_file = base / config["steps"]["visual_tags"] / f"{video['name']}.json"
        
        if vlm_file.exists():
            try:
                vlm_file.unlink()
                console.print(f"[green]✓ Deleted:[/green] {vlm_file.name}")
                deleted_count += 1
            except PermissionError:
                console.print(f"[red]✗ Permission denied:[/red] {vlm_file.name}")
            except Exception as e:
                console.print(f"[red]✗ Error deleting {vlm_file.name}:[/red] {e}")
    
    console.print(f"\n[green]Reset complete. Deleted {deleted_count} file(s).[/green]")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Video Pipeline Status Dashboard",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--reset-failed",
        action="store_true",
        help="Delete corrupt VLM files for re-processing"
    )
    
    parser.add_argument(
        "--base-dir",
        type=str,
        help="Override base directory path"
    )
    
    args = parser.parse_args()
    
    # Override config if specified
    if args.base_dir:
        CONFIG["base_dir"] = args.base_dir
    
    # Scan pipeline
    console.print("[cyan]Scanning pipeline...[/cyan]\n")
    results = scan_pipeline(CONFIG)
    
    if not results:
        return
    
    # Display dashboard
    display_dashboard(results)
    
    # Reset failed if requested
    if args.reset_failed:
        console.print()
        reset_failed_videos(results, CONFIG)


if __name__ == "__main__":
    main()
