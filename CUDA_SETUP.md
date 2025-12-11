# CUDA Setup for GPU Acceleration

## Current Status

You're seeing this warning:
```
FP16 is not supported on CPU; using FP32 instead
```

This means PyTorch is running on **CPU**, not GPU. GPU acceleration would be **10-50x faster**.

## Why CUDA Doesn't Work

### Possible Reasons:

1. **No NVIDIA GPU**: System doesn't have a CUDA-capable NVIDIA graphics card
2. **Wrong PyTorch Version**: Installed CPU-only PyTorch instead of CUDA version
3. **CUDA Toolkit Missing**: PyTorch CUDA version installed but CUDA toolkit not on system
4. **Wrong CUDA Version**: PyTorch built for different CUDA version than installed

## Check Your Setup

### 1. Check if you have NVIDIA GPU:
```powershell
nvidia-smi
```
If this works, you have an NVIDIA GPU. Note the CUDA version shown.

### 2. Check PyTorch CUDA availability:
```powershell
python -c "import torch; print('CUDA available:', torch.cuda.is_available()); print('PyTorch version:', torch.__version__)"
```

### 3. Check current PyTorch installation:
```powershell
pip show torch
```

## Install CUDA-Enabled PyTorch

### If you have NVIDIA GPU:

1. **Uninstall current PyTorch**:
```powershell
pip uninstall torch torchaudio
```

2. **Install CUDA version** (visit https://pytorch.org/get-started/locally/):

For CUDA 11.8:
```powershell
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu118
```

For CUDA 12.1:
```powershell
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
```

3. **Verify installation**:
```powershell
python -c "import torch; print('CUDA available:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'None')"
```

## Performance Comparison

### CPU (Current):
- Step 2 (36 videos): ~15-30 minutes
- Model loading: Fast
- Transcription: Very slow

### GPU with CUDA:
- Step 2 (36 videos): ~2-5 minutes
- Model loading: Slower (transfers to GPU)
- Transcription: **10-50x faster**

## Running on CPU (If No GPU)

If you don't have NVIDIA GPU or can't get CUDA working, you can still run everything on CPU:

1. **Use smaller model** (faster on CPU):
```bash
python run.py --input "./videos" --whisper-model tiny --device cpu
```

2. **Accept slower processing**:
- `tiny` model: Fastest, lower accuracy
- `base` model: Good balance (default)
- `small` model: Better accuracy, slower
- Avoid `medium` and `large` on CPU (extremely slow)

## Recommended Workflow

### Option 1: Get GPU Working (Best)
- Install CUDA-enabled PyTorch
- Use `--whisper-model base` or `small`
- Fast processing

### Option 2: CPU with Smaller Model (Good)
- Use `--whisper-model tiny --device cpu`
- Acceptable speed, decent accuracy

### Option 3: Cloud GPU (Alternative)
- Use Google Colab with GPU runtime
- Upload videos, run processing
- Download results

## Test Your Setup

After installing CUDA PyTorch, test with a small batch:

```bash
# Should now use GPU
python run.py --input "./test_videos" --step 2 --whisper-model base

# You should see:
# ✓ Whisper model loaded successfully
# (No FP16 warning - means GPU is working!)
```
