"""
Test data generator for development and testing.
Creates sample video files and script for testing the pipeline.
"""

import os
from pathlib import Path


def create_test_data(output_folder: str = "test_data"):
    """
    Create test data structure for development.
    
    Note: This creates dummy files. For real testing, you'll need actual video files.
    """
    base_path = Path(output_folder)
    base_path.mkdir(exist_ok=True)
    
    print(f"Creating test data in: {base_path.absolute()}")
    
    # Create sample script
    script_content = """
    Introduction: AI-Driven Video Editing
    
    Welcome to the future of video editing. In this video, we'll explore how artificial intelligence
    is revolutionizing the way we create and edit video content.
    
    Section 1: The Problem
    Traditional video editing is time-consuming and requires significant manual effort. Editors spend
    hours sorting through footage, creating timelines, and syncing audio.
    
    Section 2: The Solution
    Our Semantic Montage Engine uses AI to automate the tedious parts of video editing. It can
    transcribe audio, tag visual content, and even suggest edit points.
    
    Section 3: How It Works
    The system processes video in multiple steps: audio extraction, transcription, visual analysis,
    and finally, timeline generation compatible with professional NLE software.
    
    Conclusion: The Future is Here
    With AI-assisted editing, creators can focus on storytelling while the system handles the
    technical details. This is just the beginning.
    """
    
    script_path = base_path / "script.txt"
    with open(script_path, 'w', encoding='utf-8') as f:
        f.write(script_content.strip())
    print(f"✓ Created: {script_path.name}")
    
    # Create README for test data
    readme_content = """
# Test Data Folder

This folder is for testing the Semantic Montage Engine pipeline.

## Setup Instructions

1. Place your .mp4 video files in this folder
2. The script.txt file is already provided
3. Run the pipeline:

```powershell
python src/main.py --input test_data --script test_data/script.txt
```

## Expected Videos

For testing, you should add video files like:
- intro.mp4
- interview_01.mp4
- broll_landscape.mp4
- conclusion.mp4

## Output Files

After running the pipeline, you'll see:
- `*_audio.wav` - Extracted audio
- `*_transcription.json` - Transcription data
- `step1_summary.json` - Processing summary
- `step2_summary.json` - Transcription summary

## Note

This is a test/development folder. Add it to .gitignore to avoid committing large video files.
    """
    
    readme_path = base_path / "README.md"
    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write(readme_content.strip())
    print(f"✓ Created: {readme_path.name}")
    
    print("\n" + "=" * 60)
    print("Test data structure created!")
    print("=" * 60)
    print(f"\nFolder location: {base_path.absolute()}")
    print("\nNext steps:")
    print("1. Add your .mp4 video files to the test_data folder")
    print("2. Run: python src/main.py --input test_data --script test_data/script.txt")
    print()


if __name__ == "__main__":
    create_test_data()
