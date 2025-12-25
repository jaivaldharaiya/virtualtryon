#!/usr/bin/env python3
"""Simple test to debug training issues"""

import torch
import torch.nn as nn
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from config import DEVICE

# Simple model for testing
class SimpleModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = nn.Linear(3, 3)
    
    def forward(self, x):
        return self.fc(x)

# Test gradient flow
model = SimpleModel().to(DEVICE)
optimizer = torch.optim.Adam(model.parameters(), lr=0.001)

# Create dummy data
person = torch.randn(2, 3, requires_grad=True, device=DEVICE)
cloth = torch.randn(2, 3, requires_grad=True, device=DEVICE)
mask = torch.randn(2, 1, device=DEVICE)

print(f"Person requires_grad: {person.requires_grad}")
print(f"Cloth requires_grad: {cloth.requires_grad}")
print(f"Mask requires_grad: {mask.requires_grad}")

# Forward pass
output = person * (1 - mask) + cloth * mask
print(f"\nOutput requires_grad: {output.requires_grad}")
print(f"Output grad_fn: {output.grad_fn}")

# Loss computation
loss_fn = nn.L1Loss()
target = torch.randn(2, 3, device=DEVICE)
loss = loss_fn(output, target)

print(f"\nLoss requires_grad: {loss.requires_grad}")
print(f"Loss grad_fn: {loss.grad_fn}")

# Backward
try:
    loss.backward()
    print("\n✅ Backward pass successful!")
except RuntimeError as e:
    print(f"\n❌ Backward pass failed: {e}")

print("\n" + "="*70)
print("Now testing with model output...")
print("="*70)

# Test with model
person = torch.randn(2, 3, requires_grad=True, device=DEVICE)
cloth = torch.randn(2, 3, requires_grad=True, device=DEVICE)
mask = torch.randn(2, 1, device=DEVICE)

output = person * (1 - mask.expand(-1, 3)) + cloth * mask.expand(-1, 3)
print(f"\nBlended output requires_grad: {output.requires_grad}")

loss = loss_fn(output, target)
print(f"Loss requires_grad: {loss.requires_grad}")
print(f"Loss grad_fn: {loss.grad_fn}")

try:
    loss.backward()
    print("✅ Backward pass successful!")
except RuntimeError as e:
    print(f"❌ Backward pass failed: {e}")
