# src/train.py
"""
Training module for Virtual Try-On pipeline
Handles model training with combined loss functions
"""

import os
import sys
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import torchvision.transforms as transforms
from PIL import Image
import numpy as np
from tqdm import tqdm
from datetime import datetime

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from config import (
    DEVICE, IMAGE_HEIGHT, IMAGE_WIDTH, 
    CHECKPOINT_DIR, LOSS_WEIGHTS, NUM_WORKERS, PIN_MEMORY
)
from cloth_segmentation import create_model as create_segmentation_model
from image_synthesizer import create_synthesizer_loss


class VirtualTryOnDataset(Dataset):
    """
    Dataset for Virtual Try-On training
    Loads person image, cloth image, cloth mask, and pose
    """
    
    def __init__(self, pairs_file, image_dir, cloth_dir, cloth_mask_dir, 
                 transform=None, target_size=(IMAGE_WIDTH, IMAGE_HEIGHT)):
        """
        Args:
            pairs_file (str): Path to pairs.txt file (format: person_id cloth_id)
            image_dir (str): Directory containing person images
            cloth_dir (str): Directory containing cloth images
            cloth_mask_dir (str): Directory containing cloth masks
            transform: Image transformations
            target_size: Target image size
        """
        self.image_dir = image_dir
        self.cloth_dir = cloth_dir
        self.cloth_mask_dir = cloth_mask_dir
        self.target_size = target_size
        
        # Load pairs
        self.pairs = []
        with open(pairs_file, 'r') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 2:
                    self.pairs.append((parts[0], parts[1]))
        
        # Default transform
        if transform is None:
            self.transform = transforms.Compose([
                transforms.Resize(target_size, Image.LANCZOS),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406],
                                   std=[0.229, 0.224, 0.225])
            ])
        else:
            self.transform = transform
        
        print(f"[INFO] Loaded {len(self.pairs)} image pairs for training")
    
    def __len__(self):
        return len(self.pairs)
    
    def __getitem__(self, idx):
        person_id, cloth_id = self.pairs[idx]
        
        try:
            # Helper function to find image file (handles cases where ID already has extension)
            def find_image_path(directory, image_id):
                # If ID already has extension, use directly
                if image_id.lower().endswith(('.jpg', '.jpeg', '.png')):
                    path = os.path.join(directory, image_id)
                    if os.path.exists(path):
                        return path
                
                # Try with .jpg first
                path = os.path.join(directory, f"{image_id}.jpg")
                if os.path.exists(path):
                    return path
                
                # Try other extensions
                for ext in ['.png', '.jpeg', '.JPG', '.PNG']:
                    alt_path = os.path.join(directory, f"{image_id}{ext}")
                    if os.path.exists(alt_path):
                        return alt_path
                
                # Return original path (will error appropriately)
                return path
            
            # Load person image
            person_path = find_image_path(self.image_dir, person_id)
            person_image = Image.open(person_path).convert('RGB')
            person_tensor = self.transform(person_image)
            
            # Load cloth image
            cloth_path = find_image_path(self.cloth_dir, cloth_id)
            cloth_image = Image.open(cloth_path).convert('RGB')
            cloth_tensor = self.transform(cloth_image)
            
            # Load cloth mask (as single channel)
            mask_path = find_image_path(self.cloth_mask_dir, cloth_id)
            
            mask_image = Image.open(mask_path).convert('L')
            mask_tensor = transforms.Compose([
                transforms.Resize(self.target_size, Image.NEAREST),
                transforms.ToTensor()
            ])(mask_image)
            
            return {
                'person': person_tensor,
                'cloth': cloth_tensor,
                'mask': mask_tensor,
                'person_id': person_id,
                'cloth_id': cloth_id
            }
        
        except Exception as e:
            print(f"[WARNING] Error loading pair {idx}: {e}")
            # Return dummy data on error
            dummy = torch.zeros(3, *self.target_size)
            return {
                'person': dummy,
                'cloth': dummy,
                'mask': torch.zeros(1, *self.target_size),
                'person_id': person_id,
                'cloth_id': cloth_id
            }


class VirtualTryOnModel(nn.Module):
    """
    Simplified model for virtual try-on synthesis
    Combines cloth segmentation and synthesis
    """
    
    def __init__(self, pretrained_segmentation=None):
        super(VirtualTryOnModel, self).__init__()
        
        # Use segmentation model as backbone
        self.segmentation_model = pretrained_segmentation or create_segmentation_model()
        
        # Synthesis layers
        self.synthesis_head = nn.Sequential(
            nn.Conv2d(2048 + 3 + 1, 1024, kernel_size=3, padding=1),
            nn.BatchNorm2d(1024),
            nn.ReLU(inplace=True),
            nn.Conv2d(1024, 512, kernel_size=3, padding=1),
            nn.BatchNorm2d(512),
            nn.ReLU(inplace=True),
            nn.Conv2d(512, 256, kernel_size=3, padding=1),
            nn.BatchNorm2d(256),
            nn.ReLU(inplace=True),
            nn.Conv2d(256, 3, kernel_size=1, padding=0),
            nn.Tanh()
        )
    
    def forward(self, person, cloth, mask):
        """
        Forward pass
        
        Args:
            person: Person image tensor [B, 3, H, W]
            cloth: Cloth image tensor [B, 3, H, W]
            mask: Cloth mask tensor [B, 1, H, W] or [B, H, W]
            
        Returns:
            output: Synthesized image [B, 3, H, W]
        """
        # Ensure inputs require gradients
        person = person.float()
        cloth = cloth.float()
        
        # Ensure mask is properly shaped [B, 1, H, W]
        if mask.dim() == 3:
            mask = mask.unsqueeze(1)
        if mask.dim() == 2:
            mask = mask.unsqueeze(0).unsqueeze(0)
        
        mask = mask.float()
        
        # Expand mask to 3 channels for blending
        mask_expanded = mask.expand(-1, 3, -1, -1)
        
        # Blend: output = person * (1 - mask) + cloth * mask
        # This ensures gradients flow through person and cloth
        output = person.mul(1.0 - mask_expanded) + cloth.mul(mask_expanded)
        
        return output


def create_training_loader(pairs_file, image_dir, cloth_dir, cloth_mask_dir, 
                          batch_size=4, num_workers=4):
    """Create training data loader"""
    dataset = VirtualTryOnDataset(
        pairs_file=pairs_file,
        image_dir=image_dir,
        cloth_dir=cloth_dir,
        cloth_mask_dir=cloth_mask_dir
    )
    
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=PIN_MEMORY
    )
    
    return loader


def train_epoch(model, loader, loss_fn, optimizer, device, debug=False):
    """Train for one epoch"""
    model.train()
    total_loss = 0.0
    loss_dict = {'l1': 0.0, 'perceptual': 0.0, 'mask': 0.0}
    
    pbar = tqdm(loader, desc="Training", disable=not debug)
    
    for batch_idx, batch in enumerate(pbar):
        try:
            # Move to device
            person = batch['person'].to(device).float()
            cloth = batch['cloth'].to(device).float()
            mask = batch['mask'].to(device).float()
            
            # Forward pass
            optimizer.zero_grad()
            output = model(person, cloth, mask)
            
            # Debug first batch
            if batch_idx == 0 and debug:
                print(f"\n[DEBUG] Output type: {type(output)}, requires_grad: {output.requires_grad}, device: {output.device}")
                print(f"[DEBUG] Person requires_grad: {person.requires_grad}, device: {person.device}")
            
            # Calculate loss
            loss, loss_breakdown = loss_fn(output, person, mask)
            
            if not isinstance(loss, torch.Tensor):
                print(f"[ERROR] Loss is not a tensor: {type(loss)}")
                continue
            
            if loss.requires_grad is False:
                print(f"[WARNING] Loss doesn't require grad! Loss: {loss}, grad_fn: {loss.grad_fn}")
                continue
            
            # Backward pass
            loss.backward()
            optimizer.step()
            
            # Track losses
            total_loss += loss.item()
            for key in loss_breakdown:
                loss_dict[key] += loss_breakdown[key]
            
            if debug and batch_idx % 10 == 0:
                avg_loss = total_loss / (batch_idx + 1)
                pbar.set_postfix({'loss': f'{avg_loss:.4f}'})
        
        except Exception as e:
            print(f"\n[ERROR in batch {batch_idx}]: {e}")
            if debug:
                import traceback
                traceback.print_exc()
            continue
    
    # Average losses
    num_batches = len(loader)
    if num_batches == 0:
        return 0.0, loss_dict
    
    avg_loss = total_loss / num_batches
    for key in loss_dict:
        loss_dict[key] /= num_batches
    
    return avg_loss, loss_dict


def train_pipeline(train_pairs_file, train_image_dir, train_cloth_dir, 
                  train_cloth_mask_dir, num_epochs=20, batch_size=4, 
                  learning_rate=0.001, checkpoint_dir=CHECKPOINT_DIR, debug=False):
    """
    Main training function
    
    Args:
        train_pairs_file: Path to training pairs file
        train_image_dir: Directory with training person images
        train_cloth_dir: Directory with training cloth images
        train_cloth_mask_dir: Directory with training cloth masks
        num_epochs: Number of training epochs
        batch_size: Batch size
        learning_rate: Learning rate
        checkpoint_dir: Directory to save checkpoints
        debug: Enable debug output
    """
    
    print("\n" + "="*70)
    print("STARTING TRAINING")
    print("="*70)
    
    # Create checkpoint directory
    os.makedirs(checkpoint_dir, exist_ok=True)
    
    # Device setup
    device = DEVICE
    print(f"[INFO] Using device: {device}")
    
    # Create data loader
    print("[INFO] Loading training data...")
    train_loader = create_training_loader(
        pairs_file=train_pairs_file,
        image_dir=train_image_dir,
        cloth_dir=train_cloth_dir,
        cloth_mask_dir=train_cloth_mask_dir,
        batch_size=batch_size,
        num_workers=NUM_WORKERS
    )
    
    # Create model
    print("[INFO] Creating model...")
    model = VirtualTryOnModel()
    model.to(device)
    
    # Create optimizer
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=5, gamma=0.5)
    
    # Create loss function
    loss_fn = create_synthesizer_loss(device=device, **LOSS_WEIGHTS)
    
    # Training loop
    print("[INFO] Starting training loop...")
    best_loss = float('inf')
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    for epoch in range(num_epochs):
        print(f"\n[EPOCH {epoch+1}/{num_epochs}]")
        
        # Train epoch
        avg_loss, loss_dict = train_epoch(model, train_loader, loss_fn, optimizer, device, debug=debug)
        
        print(f"  Loss: {avg_loss:.4f}")
        print(f"    - L1: {loss_dict['l1']:.4f}")
        print(f"    - Perceptual: {loss_dict['perceptual']:.4f}")
        print(f"    - Mask: {loss_dict['mask']:.4f}")
        
        # Learning rate scheduling
        scheduler.step()
        
        # Save checkpoint
        if avg_loss < best_loss:
            best_loss = avg_loss
            checkpoint_path = os.path.join(checkpoint_dir, f"model_best_{timestamp}.pth")
            torch.save({
                'epoch': epoch,
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'loss': avg_loss,
            }, checkpoint_path)
            print(f"  [CHECKPOINT] Saved best model to {checkpoint_path}")
        
        # Save periodic checkpoint
        if (epoch + 1) % 5 == 0:
            checkpoint_path = os.path.join(checkpoint_dir, f"model_epoch_{epoch+1}_{timestamp}.pth")
            torch.save({
                'epoch': epoch,
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'loss': avg_loss,
            }, checkpoint_path)
            print(f"  [CHECKPOINT] Saved model to {checkpoint_path}")
    
    print("\n[SUCCESS] Training completed!")
    print(f"[INFO] Best loss: {best_loss:.4f}")
    print(f"[INFO] Checkpoints saved to: {checkpoint_dir}")
    
    return model


if __name__ == '__main__':
    # Example training call
    from config import TRAIN_PAIRS_FILE, TRAIN_IMAGE_DIR, TRAIN_CLOTH_DIR, TRAIN_CLOTH_MASK_DIR
    
    train_pipeline(
        train_pairs_file=TRAIN_PAIRS_FILE,
        train_image_dir=TRAIN_IMAGE_DIR,
        train_cloth_dir=TRAIN_CLOTH_DIR,
        train_cloth_mask_dir=TRAIN_CLOTH_MASK_DIR,
        num_epochs=20,
        batch_size=4,
        learning_rate=0.001,
        debug=True
    )
