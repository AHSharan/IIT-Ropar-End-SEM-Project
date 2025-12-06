"""Utility functions for production deployment."""

from pathlib import Path
from typing import Dict
import logging

logger = logging.getLogger("semantic_montage")


def get_folder_size(folder: Path) -> int:
    """
    Calculate total size of folder in bytes.
    
    Args:
        folder: Path to folder
        
    Returns:
        Total size in bytes
    """
    total_size = 0
    try:
        for item in folder.rglob('*'):
            if item.is_file():
                total_size += item.stat().st_size
    except Exception as e:
        logger.warning(f"Error calculating folder size: {e}")
    return total_size


def format_size(size_bytes: int) -> str:
    """
    Format bytes into human-readable size.
    
    Args:
        size_bytes: Size in bytes
        
    Returns:
        Formatted string (e.g., "1.5 GB")
    """
    size = float(size_bytes)
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def get_disk_usage_summary(output_folder: Path) -> Dict[str, str]:
    """
    Get disk usage summary for output folder.
    
    Args:
        output_folder: Path to output folder
        
    Returns:
        Dictionary with folder sizes
    """
    if not output_folder.exists():
        return {}
    
    audio_folder = output_folder / "audio"
    transcription_folder = output_folder / "transcriptions"
    metadata_folder = output_folder / "metadata"
    
    summary = {}
    
    if audio_folder.exists():
        summary['audio'] = format_size(get_folder_size(audio_folder))
    
    if transcription_folder.exists():
        summary['transcriptions'] = format_size(get_folder_size(transcription_folder))
    
    if metadata_folder.exists():
        summary['metadata'] = format_size(get_folder_size(metadata_folder))
    
    summary['total'] = format_size(get_folder_size(output_folder))
    
    return summary


def validate_disk_space(input_folder: Path, min_free_gb: float = 10.0) -> bool:
    """
    Check if there's enough disk space for processing.
    
    Args:
        input_folder: Path to input folder
        min_free_gb: Minimum free space required in GB
        
    Returns:
        True if enough space, False otherwise
    """
    try:
        import shutil
        stat = shutil.disk_usage(input_folder)
        free_gb = stat.free / (1024 ** 3)
        
        if free_gb < min_free_gb:
            logger.warning(
                f"Low disk space: {free_gb:.2f} GB free, "
                f"recommended minimum: {min_free_gb} GB"
            )
            return False
        
        logger.info(f"Disk space check: {free_gb:.2f} GB available")
        return True
        
    except Exception as e:
        logger.error(f"Failed to check disk space: {e}")
        return True  # Don't block on error


def cleanup_output_folder(output_folder: Path, confirm: bool = True) -> bool:
    """
    Clean up output folder.
    
    Args:
        output_folder: Path to output folder
        confirm: Require confirmation
        
    Returns:
        True if cleaned, False otherwise
    """
    if not output_folder.exists():
        logger.info(f"Output folder does not exist: {output_folder}")
        return False
    
    try:
        import shutil
        size_before = format_size(get_folder_size(output_folder))
        
        if confirm:
            response = input(
                f"\nDelete {output_folder}? ({size_before}) [y/N]: "
            ).strip().lower()
            if response != 'y':
                logger.info("Cleanup cancelled")
                return False
        
        shutil.rmtree(output_folder)
        logger.info(f"✓ Cleaned up {size_before} from {output_folder}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to cleanup: {e}")
        return False
