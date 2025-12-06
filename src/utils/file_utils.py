"""File operation utilities."""

from pathlib import Path
from typing import List
import logging

logger = logging.getLogger("semantic_montage")


def find_videos(folder: Path, extensions: List[str]) -> List[Path]:
    """
    Find all video files in a folder.
    
    Args:
        folder: Folder to search
        extensions: List of valid video extensions (e.g., ['.mp4', '.mov'])
        
    Returns:
        List of video file paths
    """
    if not folder.exists():
        raise FileNotFoundError(f"Folder not found: {folder}")
    
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a directory: {folder}")
    
    video_files = []
    for ext in extensions:
        # Case-insensitive search
        video_files.extend(folder.glob(f"*{ext}"))
        video_files.extend(folder.glob(f"*{ext.upper()}"))
    
    # Remove duplicates and sort
    video_files = sorted(set(video_files))
    
    logger.info(f"Found {len(video_files)} video files in {folder}")
    return video_files


def ensure_directory(path: Path) -> Path:
    """
    Ensure a directory exists, create if it doesn't.
    
    Args:
        path: Directory path
        
    Returns:
        Path object
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_output_path(input_path: Path, suffix: str, extension: str, output_folder: Path = None) -> Path:
    """
    Generate output path for processed files.
    
    Args:
        input_path: Original input file path
        suffix: Suffix to add to filename (e.g., '_audio', '_metadata')
        extension: New file extension (e.g., '.wav', '.json')
        output_folder: Optional output folder (defaults to input file's folder)
        
    Returns:
        Output file path
    """
    if output_folder is None:
        output_folder = input_path.parent
    
    stem = input_path.stem
    output_name = f"{stem}{suffix}{extension}"
    return output_folder / output_name


def read_script(script_path: Path) -> str:
    """
    Read and flatten script file to readable format.
    
    Args:
        script_path: Path to script file
        
    Returns:
        Flattened script content
    """
    if not script_path.exists():
        raise FileNotFoundError(f"Script file not found: {script_path}")
    
    with open(script_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Basic flattening: normalize whitespace
    lines = [line.strip() for line in content.split('\n') if line.strip()]
    flattened = ' '.join(lines)
    
    logger.info(f"Script loaded from {script_path} ({len(flattened)} characters)")
    return flattened
