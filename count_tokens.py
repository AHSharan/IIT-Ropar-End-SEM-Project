import json
from pathlib import Path

# Paths
summaries_folder = Path(r"E:\A_Sharan\Videos\I am MOving out\Video clipsss\.AiEditor\llm_summaries")
script_file = Path(r"E:\A_Sharan\Videos\I am MOving out\Video clipsss\.AiEditor\script\processed_script.json")

# Count summaries
total_chars = 0
file_count = 0

for summary_file in summaries_folder.glob("*_summary.json"):
    with open(summary_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
        # Count only the important fields (what we'll send to Step 5a)
        summary_text = json.dumps({
            'video_id': data.get('video_id'),
            'primary_roll_type': data.get('primary_roll_type'),
            'content_type': data.get('content_type'),
            'narrative_summary': data.get('narrative_summary'),
            'speech_summary': data.get('speech_summary'),
            'keywords': data.get('keywords'),
            'visual_keywords': data.get('visual_keywords'),
            'sequencing_recommendation': data.get('sequencing_recommendation')
        })
        total_chars += len(summary_text)
        file_count += 1

# Count script
with open(script_file, 'r', encoding='utf-8') as f:
    script_data = json.load(f)
    script_chars = len(script_data['condensed_text'])
    total_chars += script_chars

print(f"Summary Count: {file_count} videos")
print(f"Script Length: {script_chars} characters")
print(f"Total Characters: {total_chars:,}")
print(f"Estimated Tokens (÷4): {total_chars//4:,}")
print(f"Estimated Tokens (÷3.5): {int(total_chars/3.5):,}")
print(f"\nContext Window: DeepSeek-R1 supports 128K tokens")
print(f"Current Usage: {int(total_chars/3.5):,} tokens ({int(total_chars/3.5/128000*100)}% of 128K)")
