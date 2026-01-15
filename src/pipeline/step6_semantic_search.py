"""
Step 6: Semantic Video Search - Vector Embedding Video Database

This module provides semantic search capabilities over processed video metadata.
It creates vector embeddings from transcriptions, visual descriptions, and summaries,
enabling natural language queries to find relevant video segments.

Features:
- Build vector index from all processed metadata
- Natural language search queries
- Returns relevant videos with timestamps and context
- Supports keyword fallback when embeddings unavailable
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import re

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """Represents a search result with video and relevance info."""
    video_id: str
    video_path: str
    score: float
    match_type: str  # 'transcript', 'visual', 'summary', 'digest'
    matched_text: str
    timestamp: Optional[float] = None
    duration: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'video_id': self.video_id,
            'video_path': self.video_path,
            'score': round(self.score, 3),
            'match_type': self.match_type,
            'matched_text': self.matched_text[:200] + '...' if len(self.matched_text) > 200 else self.matched_text,
            'timestamp': self.timestamp,
            'duration': self.duration
        }


class SemanticVideoSearch:
    """
    Vector Embedding Video Database for semantic search.
    
    Indexes all processed metadata and enables natural language queries
    to find relevant video segments.
    """
    
    def __init__(self, metadata_folder: Path):
        """
        Initialize the search engine.
        
        Args:
            metadata_folder: Path to .AiEditor folder containing processed metadata
        """
        self.metadata_folder = Path(metadata_folder)
        self.index: Dict[str, Dict[str, Any]] = {}
        self.embeddings_available = False
        self.model = None
        
        # Try to load sentence-transformers for semantic search
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
            self.embeddings_available = True
            logger.info("Semantic search enabled (sentence-transformers loaded)")
        except ImportError:
            logger.info("Semantic search unavailable, using keyword search (install sentence-transformers for better results)")
        
        # Build index on initialization
        self._build_index()
    
    def _build_index(self) -> None:
        """Build search index from all available metadata."""
        logger.info("Building video search index...")
        
        # Load transcriptions
        transcriptions_folder = self.metadata_folder / "transcriptions"
        if transcriptions_folder.exists():
            for file in transcriptions_folder.glob("*_transcription.json"):
                # Handle both patterns: VID_xxx_transcription.json and xxx_audio_transcription.json
                video_id = file.stem.replace('_audio_transcription', '').replace('_transcription', '')
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    if video_id not in self.index:
                        self.index[video_id] = {'texts': [], 'metadata': {}}
                    
                    # Extract transcript text
                    transcript = data.get('text', '')
                    if transcript:
                        self.index[video_id]['texts'].append({
                            'type': 'transcript',
                            'text': transcript,
                            'source': str(file)
                        })
                    
                    # Store metadata
                    self.index[video_id]['metadata']['duration'] = data.get('duration', 0)
                    self.index[video_id]['metadata']['language'] = data.get('language', 'unknown')
                    
                except Exception as e:
                    logger.warning(f"Failed to load transcription {file}: {e}")
        
        # Load visual tags
        visual_folder = self.metadata_folder / "visual_tags"
        if visual_folder.exists():
            # Support both patterns: *_tags.json and *.json (without _tags suffix)
            for file in visual_folder.glob("*.json"):
                video_id = file.stem.replace('_tags', '')
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    if video_id not in self.index:
                        self.index[video_id] = {'texts': [], 'metadata': {}}
                    
                    # Extract visual descriptions from timeline or keyframes
                    timeline = data.get('timeline', []) or data.get('keyframes', [])
                    for item in timeline:
                        # Get description from multiple possible fields
                        desc = item.get('description', '')
                        scene_desc = item.get('scene', {}).get('description', '') if isinstance(item.get('scene'), dict) else ''
                        combined = f"{desc} {scene_desc}".strip()
                        
                        if combined:
                            self.index[video_id]['texts'].append({
                                'type': 'visual',
                                'text': combined,
                                'timestamp': item.get('timestamp', 0),
                                'source': str(file)
                            })
                    
                    # Store video path if available
                    if 'video_path' in data:
                        self.index[video_id]['metadata']['video_path'] = data['video_path']
                    
                except Exception as e:
                    logger.warning(f"Failed to load visual tags {file}: {e}")
        
        # Load LLM summaries
        summaries_folder = self.metadata_folder / "llm_summaries"
        if summaries_folder.exists():
            for file in summaries_folder.glob("*_summary.json"):
                video_id = file.stem.replace('_summary', '')
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    if video_id not in self.index:
                        self.index[video_id] = {'texts': [], 'metadata': {}}
                    
                    summary = data.get('summary', '') or data.get('content', '')
                    if summary:
                        self.index[video_id]['texts'].append({
                            'type': 'summary',
                            'text': summary,
                            'source': str(file)
                        })
                    
                    # Store roll type if available
                    self.index[video_id]['metadata']['roll_type'] = data.get('roll_type', 'unknown')
                    
                except Exception as e:
                    logger.warning(f"Failed to load summary {file}: {e}")
        
        # Load digest metadata
        digest_folder = self.metadata_folder / "digest_metadata"
        if digest_folder.exists():
            for file in digest_folder.glob("*_digest.json"):
                video_id = file.stem.replace('_digest', '')
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    if video_id not in self.index:
                        self.index[video_id] = {'texts': [], 'metadata': {}}
                    
                    # Keywords and content type
                    keywords = data.get('keywords', [])
                    content_type = data.get('content_type', '')
                    digest_text = f"{content_type} {' '.join(keywords)}"
                    
                    if digest_text.strip():
                        self.index[video_id]['texts'].append({
                            'type': 'digest',
                            'text': digest_text,
                            'source': str(file)
                        })
                    
                except Exception as e:
                    logger.warning(f"Failed to load digest {file}: {e}")
        
        # Load video paths from step1 summary
        step1_path = self.metadata_folder / "step1_summary.json"
        if step1_path.exists():
            try:
                with open(step1_path, 'r', encoding='utf-8') as f:
                    step1_data = json.load(f)
                results = step1_data.get('results', {})
                for video_id, info in results.items():
                    if video_id in self.index:
                        self.index[video_id]['metadata']['video_path'] = info.get('video_path', '')
                        self.index[video_id]['metadata']['filename'] = info.get('filename', '')
            except Exception as e:
                logger.warning(f"Failed to load step1 summary: {e}")
        
        # Generate embeddings if available
        if self.embeddings_available and self.model:
            self._generate_embeddings()
        
        logger.info(f"Indexed {len(self.index)} videos with {sum(len(v['texts']) for v in self.index.values())} text segments")
    
    def _generate_embeddings(self) -> None:
        """Generate embeddings for all indexed text."""
        logger.info("Generating vector embeddings...")
        
        for video_id, data in self.index.items():
            for text_item in data['texts']:
                try:
                    embedding = self.model.encode(text_item['text'], convert_to_numpy=True)
                    text_item['embedding'] = embedding
                except Exception as e:
                    logger.warning(f"Failed to generate embedding for {video_id}: {e}")
        
        logger.info("Embeddings generated successfully")
    
    def search(self, query: str, top_k: int = 10, match_type: Optional[str] = None) -> List[SearchResult]:
        """
        Search for videos matching the query.
        
        Args:
            query: Natural language search query
            top_k: Maximum number of results to return
            match_type: Filter by type ('transcript', 'visual', 'summary', 'digest') or None for all
        
        Returns:
            List of SearchResult objects sorted by relevance
        """
        if not self.index:
            logger.warning("Search index is empty. Run pipeline first to process videos.")
            return []
        
        results: List[SearchResult] = []
        
        if self.embeddings_available and self.model:
            # Semantic search using embeddings
            results = self._semantic_search(query, top_k, match_type)
        else:
            # Fallback to keyword search
            results = self._keyword_search(query, top_k, match_type)
        
        return results
    
    def _semantic_search(self, query: str, top_k: int, match_type: Optional[str]) -> List[SearchResult]:
        """Perform semantic search using embeddings."""
        import numpy as np
        
        query_embedding = self.model.encode(query, convert_to_numpy=True)
        
        scored_results = []
        
        for video_id, data in self.index.items():
            for text_item in data['texts']:
                if match_type and text_item['type'] != match_type:
                    continue
                
                if 'embedding' not in text_item:
                    continue
                
                # Cosine similarity
                similarity = np.dot(query_embedding, text_item['embedding']) / (
                    np.linalg.norm(query_embedding) * np.linalg.norm(text_item['embedding'])
                )
                
                result = SearchResult(
                    video_id=video_id,
                    video_path=data['metadata'].get('video_path', ''),
                    score=float(similarity),
                    match_type=text_item['type'],
                    matched_text=text_item['text'],
                    timestamp=text_item.get('timestamp'),
                    duration=data['metadata'].get('duration')
                )
                scored_results.append(result)
        
        # Sort by score descending
        scored_results.sort(key=lambda x: x.score, reverse=True)
        
        return scored_results[:top_k]
    
    def _keyword_search(self, query: str, top_k: int, match_type: Optional[str]) -> List[SearchResult]:
        """Fallback keyword-based search."""
        query_terms = set(query.lower().split())
        
        scored_results = []
        
        for video_id, data in self.index.items():
            for text_item in data['texts']:
                if match_type and text_item['type'] != match_type:
                    continue
                
                text_lower = text_item['text'].lower()
                
                # Count matching terms
                matches = sum(1 for term in query_terms if term in text_lower)
                
                if matches > 0:
                    # Score based on term matches and text length
                    score = matches / len(query_terms)
                    
                    result = SearchResult(
                        video_id=video_id,
                        video_path=data['metadata'].get('video_path', ''),
                        score=score,
                        match_type=text_item['type'],
                        matched_text=text_item['text'],
                        timestamp=text_item.get('timestamp'),
                        duration=data['metadata'].get('duration')
                    )
                    scored_results.append(result)
        
        # Sort by score descending
        scored_results.sort(key=lambda x: x.score, reverse=True)
        
        return scored_results[:top_k]
    
    def get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Get all indexed information for a specific video."""
        if video_id in self.index:
            return {
                'video_id': video_id,
                'metadata': self.index[video_id]['metadata'],
                'text_segments': len(self.index[video_id]['texts']),
                'types': list(set(t['type'] for t in self.index[video_id]['texts']))
            }
        return None
    
    def list_videos(self) -> List[Dict[str, Any]]:
        """List all indexed videos with basic info."""
        return [
            {
                'video_id': vid,
                'filename': data['metadata'].get('filename', vid),
                'duration': data['metadata'].get('duration', 0),
                'roll_type': data['metadata'].get('roll_type', 'unknown'),
                'segments': len(data['texts'])
            }
            for vid, data in self.index.items()
        ]


def run_search(metadata_folder: Path, query: str, top_k: int = 10, 
               match_type: Optional[str] = None, output_json: bool = False) -> List[SearchResult]:
    """
    Run semantic search on processed video metadata.
    
    Args:
        metadata_folder: Path to .AiEditor folder
        query: Search query string
        top_k: Number of results to return
        match_type: Filter by 'transcript', 'visual', 'summary', or 'digest'
        output_json: If True, print JSON output
    
    Returns:
        List of SearchResult objects
    """
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    
    console = Console()
    
    # Initialize search engine
    search_engine = SemanticVideoSearch(metadata_folder)
    
    # Perform search
    results = search_engine.search(query, top_k=top_k, match_type=match_type)
    
    if output_json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        # Display results
        if not results:
            console.print(Panel("[yellow]No results found for your query.[/yellow]", title="Search Results"))
            return results
        
        console.print(Panel(
            f"[bold green]Found {len(results)} results for:[/bold green] \"{query}\"",
            title="🔍 Semantic Video Search"
        ))
        
        table = Table(show_header=True, header_style="bold cyan")
        table.add_column("Rank", style="dim", width=4)
        table.add_column("Video", width=20)
        table.add_column("Score", width=8)
        table.add_column("Type", width=10)
        table.add_column("Matched Content", width=50)
        
        for i, result in enumerate(results, 1):
            # Truncate matched text for display
            matched = result.matched_text[:80] + "..." if len(result.matched_text) > 80 else result.matched_text
            matched = matched.replace('\n', ' ')
            
            table.add_row(
                str(i),
                result.video_id[:18] + "..." if len(result.video_id) > 18 else result.video_id,
                f"{result.score:.3f}",
                result.match_type,
                matched
            )
        
        console.print(table)
        
        # Show search mode
        mode = "🧠 Semantic (vector embeddings)" if search_engine.embeddings_available else "📝 Keyword (install sentence-transformers for semantic)"
        console.print(f"\n[dim]Search mode: {mode}[/dim]")
    
    return results
