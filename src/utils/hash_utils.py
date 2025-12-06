"""Hash generation utilities for file identification."""

import hashlib
from pathlib import Path
import logging

logger = logging.getLogger("semantic_montage")


def generate_file_id(file_path: Path, algorithm: str = "sha256") -> str:
    """
    Generate a unique file ID using cryptographic hash.
    
    Args:
        file_path: Path to file
        algorithm: Hash algorithm (sha256, md5, etc.)
        
    Returns:
        Hexadecimal hash string
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    hash_func = hashlib.new(algorithm)
    
    # Read file in chunks for memory efficiency
    chunk_size = 8192
    with open(file_path, 'rb') as f:
        while chunk := f.read(chunk_size):
            hash_func.update(chunk)
    
    file_id = hash_func.hexdigest()
    logger.debug(f"Generated {algorithm} hash for {file_path.name}: {file_id[:16]}...")
    
    return file_id


def generate_quick_id(file_path: Path) -> str:
    """
    Generate a quick file ID based on path and size (faster, not cryptographic).
    
    Args:
        file_path: Path to file
        
    Returns:
        Hash string
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    stat = file_path.stat()
    
    # Combine path, size, and modification time
    content = f"{file_path.absolute()}:{stat.st_size}:{stat.st_mtime}"
    file_id = hashlib.sha256(content.encode()).hexdigest()
    
    return file_id
