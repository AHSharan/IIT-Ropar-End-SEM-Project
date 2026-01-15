"""Pipeline modules for video processing."""

from pipeline.script_processor import ScriptProcessor

# Import conditionally to avoid dependency issues
try:
    from pipeline.step1_ingestion import Step1Ingestion
except ImportError:
    Step1Ingestion = None

try:
    from pipeline.step2_transcription import Step2Transcription
except ImportError:
    Step2Transcription = None

try:
    from pipeline.step3_visual_tagging import Step3VisualTagging
except ImportError:
    Step3VisualTagging = None

from pipeline.step4_merger import Step4Merger
from pipeline.step4b_compressor import Step4bCompressor
from pipeline.step4c_llm_summarizer import Step4cLLMSummarizer
from pipeline.step4d_transcript_extractor import Step4dTranscriptExtractor
from pipeline.step4e_digest_creator import Step4eDigestCreator
from pipeline.step5a_video_sequencer import Step5aVideoSequencer
from pipeline.step5a_video_sequencer_v2 import Step5aVideoSequencerV2
from pipeline.step5b_xml_generator import Step5bXMLGenerator
from pipeline.step6_semantic_search import SemanticVideoSearch, run_search

__all__ = [
    "ScriptProcessor",
    "Step1Ingestion",
    "Step2Transcription",
    "Step3VisualTagging",
    "Step4Merger",
    "Step4bCompressor",
    "Step4cLLMSummarizer",
    "Step4dTranscriptExtractor",
    "Step4eDigestCreator",
    "Step5aVideoSequencer",
    "Step5aVideoSequencerV2",
    "Step5bXMLGenerator",
    "SemanticVideoSearch",
    "run_search",
]
