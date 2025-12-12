"detelt thie file on imapct"
import torch
import bitsandbytes as bnb

print(f"CUDA Available: {torch.cuda.is_available()}")
try:
    # Try to load a 4-bit linear layer (this triggers the DLL load)
    layer = bnb.nn.Linear4bit(10, 10, quantization_config=None)
    print("SUCCESS: BitsAndBytes 4-bit loaded correctly!")
except Exception as e:
    print(f"FAILURE: {e}")
    # If this fails, it means it's falling back to CPU