"""
Step 4f: Metadata Validator & Fixer
Validates and repairs metadata propagation issues across all pipeline steps.
"""

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.table import Table

console = Console()


class Step4fMetadataValidator:
    """Validates and repairs metadata across pipeline outputs."""
    
    def __init__(self, output_base: Path, logger=None):
        self.output_base = Path(output_base)
        self.logger = logger or console
        
        # Define all metadata paths
        self.step1_summary = self.output_base / "metadata" / "step1_summary.json"
        self.visual_tags_dir = self.output_base / "visual_tags"
        self.final_metadata_dir = self.output_base / "final_metadata"
        self.compressed_metadata_dir = self.output_base / "compressed_metadata"
        self.digest_metadata_dir = self.output_base / "digest_metadata"
        
        self.step1_data = None
        self.issues_found = []
        self.fixes_applied = []
    
    def run(self) -> Dict[str, Any]:
        """Run validation and repair process."""
        console.print(Panel.fit(
            "[bold cyan]Step 4f: Metadata Validation & Repair[/bold cyan]",
            border_style="cyan"
        ))
        
        # Load Step 1 summary (source of truth)
        if not self._load_step1_summary():
            return {"success": False, "error": "Step 1 summary not found"}
        
        # Run validation checks
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}")) as progress:
            task = progress.add_task("Validating metadata...", total=None)
            
            self._check_visual_tags()
            self._check_final_metadata()
            self._check_compressed_metadata()
            self._check_digest_metadata()
            
            progress.update(task, completed=True)
        
        # Apply fixes
        if self.issues_found:
            console.print(f"\n[yellow]⚠ Found {len(self.issues_found)} issues[/yellow]")
            self._apply_fixes()
        else:
            console.print("\n[green]✓ All metadata is valid![/green]")
        
        # Generate report
        self._print_report()
        
        return {
            "success": True,
            "issues_found": len(self.issues_found),
            "fixes_applied": len(self.fixes_applied),
            "issues": self.issues_found,
            "fixes": self.fixes_applied
        }
    
    def _load_step1_summary(self) -> bool:
        """Load Step 1 summary JSON (source of truth for metadata)."""
        if not self.step1_summary.exists():
            console.print("[red]✗ Step 1 summary not found. Run Step 1 first.[/red]")
            return False
        
        with open(self.step1_summary, 'r', encoding='utf-8') as f:
            self.step1_data = json.load(f)
        
        console.print(f"[green]✓ Loaded Step 1 metadata for {len(self.step1_data.get('results', {}))} videos[/green]")
        return True
    
    def _get_metadata_by_video_name(self, video_name: str) -> Optional[Dict[str, Any]]:
        """Find metadata in step1_summary by video filename."""
        for file_id, data in self.step1_data.get('results', {}).items():
            if data.get('video_name') == video_name:
                return data.get('metadata', {})
        return None
    
    def _check_visual_tags(self):
        """Check visual_tags files for missing metadata."""
        if not self.visual_tags_dir.exists():
            return
        
        for visual_file in self.visual_tags_dir.glob("*.json"):
            with open(visual_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            video_name = visual_file.stem + ".mp4"
            
            # Check if metadata is missing or zeroed
            if (data.get('duration', 0) == 0 or 
                data.get('fps', 0) == 0 or 
                data.get('width', 0) == 0):
                
                step1_meta = self._get_metadata_by_video_name(video_name)
                if step1_meta:
                    self.issues_found.append({
                        "type": "visual_tags_metadata",
                        "file": str(visual_file),
                        "issue": "Missing duration/fps/resolution",
                        "fix": "Update from Step 1 metadata"
                    })
    
    def _check_final_metadata(self):
        """Check final_metadata files for missing metadata."""
        if not self.final_metadata_dir.exists():
            return
        
        for final_file in self.final_metadata_dir.glob("*_merged.json"):
            with open(final_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            video_name = final_file.stem.replace('_merged', '') + ".mp4"
            meta = data.get('metadata', {})
            
            if (meta.get('duration', 0) == 0 or 
                meta.get('fps', 0) == 0 or 
                meta.get('width', 0) == 0 or
                data.get('duration_seconds', 0) == 0):  # Check root-level duration_seconds
                
                step1_meta = self._get_metadata_by_video_name(video_name)
                if step1_meta:
                    self.issues_found.append({
                        "type": "final_metadata",
                        "file": str(final_file),
                        "issue": "Missing duration/fps/resolution or duration_seconds",
                        "fix": "Update from Step 1 metadata"
                    })
    
    def _check_compressed_metadata(self):
        """Check compressed_metadata files."""
        if not self.compressed_metadata_dir.exists():
            return
        
        for compressed_file in self.compressed_metadata_dir.glob("*_compressed.json"):
            with open(compressed_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if data.get('duration_seconds', 0) == 0 or data.get('fps', 0) == 0:
                video_name = compressed_file.stem.replace('_compressed', '') + ".mp4"
                step1_meta = self._get_metadata_by_video_name(video_name)
                if step1_meta:
                    self.issues_found.append({
                        "type": "compressed_metadata",
                        "file": str(compressed_file),
                        "issue": "Missing duration/fps",
                        "fix": "Update from Step 1 metadata"
                    })
    
    def _check_digest_metadata(self):
        """Check digest_metadata files."""
        if not self.digest_metadata_dir.exists():
            return
        
        for digest_file in self.digest_metadata_dir.glob("*_digest.json"):
            with open(digest_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if data.get('duration_seconds', 0) == 0 or len(data.get('segments', [])) == 0:
                self.issues_found.append({
                    "type": "digest_metadata",
                    "file": str(digest_file),
                    "issue": "Missing duration or zero segments",
                    "fix": "Regenerate from compressed metadata"
                })
    
    def _apply_fixes(self):
        """Apply all fixes."""
        console.print("\n[cyan]Applying fixes...[/cyan]")
        
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}")) as progress:
            task = progress.add_task(f"Fixing {len(self.issues_found)} issues...", total=len(self.issues_found))
            
            for issue in self.issues_found:
                if issue['type'] == 'visual_tags_metadata':
                    self._fix_visual_tags(issue)
                elif issue['type'] == 'final_metadata':
                    self._fix_final_metadata(issue)
                elif issue['type'] == 'compressed_metadata':
                    self._fix_compressed_metadata(issue)
                elif issue['type'] == 'digest_metadata':
                    console.print(f"[yellow]  ⚠ Digest metadata needs Step 4e rerun: {Path(issue['file']).name}[/yellow]")
                
                progress.advance(task)
    
    def _fix_visual_tags(self, issue: Dict):
        """Fix visual_tags metadata."""
        file_path = Path(issue['file'])
        video_name = file_path.stem + ".mp4"
        step1_meta = self._get_metadata_by_video_name(video_name)
        
        if not step1_meta:
            return
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Update metadata
        data['duration'] = step1_meta.get('duration', 0)
        data['width'] = step1_meta.get('width', 0)
        data['height'] = step1_meta.get('height', 0)
        data['fps'] = step1_meta.get('fps', 0)
        data['codec'] = step1_meta.get('codec', 'unknown')
        data['bitrate'] = step1_meta.get('size_bytes', 0)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        
        self.fixes_applied.append(f"✓ Fixed {file_path.name}")
    
    def _fix_final_metadata(self, issue: Dict):
        """Fix final_metadata."""
        file_path = Path(issue['file'])
        video_name = file_path.stem.replace('_merged', '') + ".mp4"
        step1_meta = self._get_metadata_by_video_name(video_name)
        
        if not step1_meta:
            return
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Update metadata section
        data['metadata'] = {
            'duration': step1_meta.get('duration', 0),
            'width': step1_meta.get('width', 0),
            'height': step1_meta.get('height', 0),
            'fps': step1_meta.get('fps', 0),
            'codec': step1_meta.get('codec', 'unknown'),
            'bitrate': step1_meta.get('size_bytes', 0)
        }
        
        # Add duration_seconds at root level for sequencer compatibility
        data['duration_seconds'] = step1_meta.get('duration', 0)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        
        self.fixes_applied.append(f"✓ Fixed {file_path.name}")
    
    def _fix_compressed_metadata(self, issue: Dict):
        """Fix compressed_metadata."""
        file_path = Path(issue['file'])
        video_name = file_path.stem.replace('_compressed', '') + ".mp4"
        step1_meta = self._get_metadata_by_video_name(video_name)
        
        if not step1_meta:
            return
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Update metadata
        data['duration_seconds'] = step1_meta.get('duration', 0)
        data['fps'] = step1_meta.get('fps', 0)
        data['width'] = step1_meta.get('width', 0)
        data['height'] = step1_meta.get('height', 0)
        data['codec'] = step1_meta.get('codec', 'unknown')
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        
        self.fixes_applied.append(f"✓ Fixed {file_path.name}")
    
    def _print_report(self):
        """Print validation report."""
        console.print("\n" + "="*60)
        console.print("[bold cyan]Metadata Validation Report[/bold cyan]")
        console.print("="*60)
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Category", style="cyan")
        table.add_column("Status", justify="center")
        table.add_column("Count", justify="right")
        
        # Count issues by type
        issue_types = {}
        for issue in self.issues_found:
            issue_types[issue['type']] = issue_types.get(issue['type'], 0) + 1
        
        categories = {
            'visual_tags_metadata': 'Visual Tags',
            'final_metadata': 'Final Metadata',
            'compressed_metadata': 'Compressed Metadata',
            'digest_metadata': 'Digest Metadata'
        }
        
        for key, name in categories.items():
            count = issue_types.get(key, 0)
            status = "[green]✓[/green]" if count == 0 else "[yellow]⚠[/yellow]"
            table.add_row(name, status, str(count))
        
        console.print(table)
        
        if self.fixes_applied:
            console.print(f"\n[green]✓ Applied {len(self.fixes_applied)} fixes[/green]")
        
        # Print recommendations
        if any(i['type'] == 'digest_metadata' for i in self.issues_found):
            console.print("\n[yellow]⚠ Recommendation: Run Step 4e to regenerate digest files[/yellow]")
        
        console.print()
