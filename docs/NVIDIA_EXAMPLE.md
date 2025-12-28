# NVIDIA Vision API - Quick Start Example

## Setup

1. Get your NVIDIA API key from: https://build.nvidia.com/
2. Copy the key (starts with `nvapi-...`)

## Usage Examples

### Basic Usage with NVIDIA API

```powershell
# Run Step 3 with NVIDIA cloud inference
python src/main.py --input ./videos --step 3 --vision-model nvidia --nvidia-api-key nvapi-YOUR_KEY_HERE
```

### Full Pipeline with NVIDIA

```powershell
# Run all steps with NVIDIA vision analysis
python src/main.py --input ./videos --vision-model nvidia --nvidia-api-key nvapi-YOUR_KEY_HERE
```

### Phase-by-Phase Execution

```powershell
# Phase 3a: Extract frames only (no vision model needed)
python src/main.py --input ./videos --step 3 --phase 3a

# Phase 3b: Analyze with NVIDIA API
python src/main.py --input ./videos --step 3 --phase 3b --vision-model nvidia --nvidia-api-key nvapi-YOUR_KEY_HERE
```

### Compare Models

```powershell
# First, run with Qwen2-VL (local GPU)
python src/main.py --input ./videos/sample --step 3 --vision-model qwen2vl --device cuda

# Then, run with NVIDIA API (cloud)
python src/main.py --input ./videos/sample --step 3 --vision-model nvidia --nvidia-api-key nvapi-YOUR_KEY --overwrite
```

## Example Output

Both models produce identical JSON structure:

```json
{
  "description": "A woman wearing a white polka-dotted top holds a yellow water bottle while smiling at the camera. The outdoor setting features lush greenery in the background creating a natural, relaxed atmosphere.",
  "people": {
    "count": 1,
    "visible": true,
    "faces_visible": 1,
    "actions": ["holding water bottle", "smiling at camera"],
    "expressions": ["happy", "cheerful"]
  },
  "scene": {
    "location_type": "outdoor",
    "indoor_outdoor": "outdoor",
    "lighting": "natural",
    "time_of_day": "day",
    "description": "Outdoor environment with greenery, trees, and natural sunlight"
  },
  "camera": {
    "shot_type": "close-up",
    "angle": "eye-level",
    "movement": "static"
  },
  "mood": "positive and upbeat",
  "frame_path": "temp_frames/abc123.../frame_0005.jpg",
  "model": "nvidia-llama-3.2-90b-vision"
}
```

## Key Differences

| Aspect | Qwen2-VL | NVIDIA API |
|--------|----------|------------|
| **Setup** | Requires GPU | Works anywhere |
| **Speed** | 1-2 sec/frame | 2-3 sec/frame |
| **Cost** | Free | API credits |
| **Quality** | Very Good (2B) | Excellent (90B) |
| **Privacy** | 100% local | Cloud processing |

## Troubleshooting

### "NVIDIA API key is required"
Make sure to provide the key with `--nvidia-api-key` flag.

### "Rate limit exceeded"
NVIDIA API has rate limits. Wait a few minutes and retry, or upgrade your plan.

### "Connection timeout"
Check your internet connection. The tool will automatically retry failed frames.

### "Unexpected API response"
Verify your API key is valid and active at https://build.nvidia.com/

## Cost Estimation

Contact NVIDIA or check their pricing page for current API costs. 

**Example calculation:**
- 36 videos × 25 frames = 900 frames
- At $X per 1000 frames = $Y total

Check: https://build.nvidia.com/pricing

## Security Best Practices

1. **Never commit API keys** to version control
2. Use environment variables:
   ```powershell
   $env:NVIDIA_API_KEY = "nvapi-..."
   python src/main.py --input ./videos --step 3 --vision-model nvidia --nvidia-api-key $env:NVIDIA_API_KEY
   ```
3. Rotate keys periodically
4. Use separate keys for dev/prod

## Support

For NVIDIA API issues:
- Documentation: https://docs.nvidia.com/
- Support: NVIDIA Developer Forums
- Billing: NVIDIA Account Portal

For pipeline integration issues:
- Check VISION_MODELS.md documentation
- Review error logs in console output
- Ensure `requests` library is installed
