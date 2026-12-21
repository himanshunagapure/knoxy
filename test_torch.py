import torch

print("PyTorch imported successfully", flush=True)
print("Version:", torch.__version__, flush=True)

x = torch.tensor([1.0, 2.0, 3.0])

print("Tensor created:", x, flush=True)

y = x * 2

print("Tensor calculation:", y, flush=True)

print("PyTorch test completed", flush=True)