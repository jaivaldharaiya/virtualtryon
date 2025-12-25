# src/image_synthesizer.py
"""
Image synthesis and blending module for virtual try-on
"""

import torch
import torch.nn as nn
import numpy as np
from PIL import Image
import cv2
import os
import sys

sys.path.append(os.path.abspath(os.path.dirname(__file__)))
from config import IMAGE_HEIGHT, IMAGE_WIDTH, DEVICE, USE_CUDA


def blend_images(person_image, warped_cloth, alpha=0.7):
    """
    Blend warped cloth with person image using simple alpha blending
    
    Args:
        person_image (PIL.Image): Original person image
        warped_cloth (np.ndarray): Warped cloth image
        alpha (float): Blending factor (0-1)
        
    Returns:
        PIL.Image: Blended result
    """
    try:
        # Convert person image to numpy array
        person_array = np.array(person_image)
        
        # Ensure warped cloth is in the right format
        if isinstance(warped_cloth, Image.Image):
            warped_cloth = np.array(warped_cloth)
        
        # Normalize warped cloth if needed
        if warped_cloth.dtype != np.uint8:
            if warped_cloth.max() <= 1.0:
                warped_cloth = (warped_cloth * 255).astype(np.uint8)
            else:
                warped_cloth = warped_cloth.astype(np.uint8)
        
        # Ensure both images have same shape
        if person_array.shape != warped_cloth.shape:
            warped_cloth = cv2.resize(warped_cloth, 
                                     (person_array.shape[1], person_array.shape[0]))
        
        # Alpha blending
        blended = cv2.addWeighted(person_array, 1 - alpha, warped_cloth, alpha, 0)
        
        return Image.fromarray(blended.astype(np.uint8))
        
    except Exception as e:
        print(f"[ERROR] Image blending failed: {e}")
        return Image.fromarray(warped_cloth.astype(np.uint8)) if isinstance(warped_cloth, np.ndarray) else warped_cloth


def poisson_blend(person_image, warped_cloth, mask=None):
    """
    Advanced Poisson blending for seamless integration
    
    Args:
        person_image (PIL.Image): Original person image
        warped_cloth (np.ndarray): Warped cloth image
        mask (np.ndarray): Optional mask for blending
        
    Returns:
        PIL.Image: Poisson blended result
    """
    try:
        person_array = np.array(person_image)
        
        # Convert warped cloth if needed
        if isinstance(warped_cloth, Image.Image):
            warped_cloth = np.array(warped_cloth)
        
        if warped_cloth.dtype != np.uint8:
            if warped_cloth.max() <= 1.0:
                warped_cloth = (warped_cloth * 255).astype(np.uint8)
            else:
                warped_cloth = warped_cloth.astype(np.uint8)
        
        # Ensure same dimensions
        if person_array.shape != warped_cloth.shape:
            warped_cloth = cv2.resize(warped_cloth, 
                                     (person_array.shape[1], person_array.shape[0]))
        
        # If no mask provided, create binary mask
        if mask is None:
            mask = np.ones((person_array.shape[0], person_array.shape[1]), dtype=np.uint8) * 255
        else:
            if isinstance(mask, Image.Image):
                mask = np.array(mask)
            if len(mask.shape) == 3:
                mask = cv2.cvtColor(mask, cv2.COLOR_RGB2GRAY)
        
        # Create a center point for Poisson blending
        height, width = person_array.shape[:2]
        center = (width // 2, height // 2)
        
        # Apply Poisson blending
        try:
            blended = cv2.seamlessClone(
                warped_cloth,
                person_array,
                mask,
                center,
                cv2.NORMAL_CLONE
            )
            return Image.fromarray(blended.astype(np.uint8))
        except Exception as e:
            print(f"[WARNING] Poisson blending failed: {e}, using alpha blending instead")
            return blend_images(person_image, warped_cloth, alpha=0.7)
        
    except Exception as e:
        print(f"[ERROR] Poisson blend error: {e}")
        return Image.fromarray(warped_cloth.astype(np.uint8)) if isinstance(warped_cloth, np.ndarray) else warped_cloth


class PerceptualLoss(nn.Module):
    """
    Perceptual loss based on VGG19 features for training
    """
    def __init__(self, device=DEVICE):
        super(PerceptualLoss, self).__init__()
        self.device = device
        self.vgg = self._load_vgg19()
        
    def _load_vgg19(self):
        """Load pre-trained VGG19 model"""
        try:
            import torchvision.models as models
            vgg = models.vgg19(pretrained=True)
            # Use only up to relu5_4
            self.vgg_layers = nn.Sequential(*list(vgg.features.children())[:36])
            self.vgg_layers.to(self.device)
            for param in self.vgg_layers.parameters():
                param.requires_grad = False
            return self.vgg_layers
        except Exception as e:
            print(f"[WARNING] Could not load VGG19: {e}")
            return None
    
    def forward(self, output, target):
        """
        Calculate perceptual loss between output and target
        """
        if self.vgg is None:
            return torch.tensor(0.0, device=self.device)
        
        try:
            output_features = self.vgg(output)
            target_features = self.vgg(target)
            loss = torch.nn.functional.l1_loss(output_features, target_features)
            return loss
        except Exception as e:
            print(f"[WARNING] Perceptual loss calculation failed: {e}")
            return torch.tensor(0.0, device=self.device)


class SynthesizerLoss(nn.Module):
    """
    Combined loss function for image synthesis
    """
    def __init__(self, device=DEVICE, l1_weight=1.0, perceptual_weight=0.1, mask_weight=0.5):
        super(SynthesizerLoss, self).__init__()
        self.device = device
        self.l1_weight = l1_weight
        self.perceptual_weight = perceptual_weight
        self.mask_weight = mask_weight
        
        self.l1_loss = nn.L1Loss()
        self.perceptual_loss = PerceptualLoss(device=device)
    
    def forward(self, output, target, mask=None):
        """
        Calculate combined loss
        
        Args:
            output: Generated image [B, 3, H, W]
            target: Target image [B, 3, H, W]
            mask: Optional segmentation mask [B, 1, H, W]
            
        Returns:
            Total loss, loss breakdown dict
        """
        # Ensure all tensors are float
        output = output.float()
        target = target.float()
        
        # Simple L1 loss
        loss_l1 = self.l1_loss(output, target)
        
        # Initialize other losses to zero (as scalars, not tensors to avoid gradient issues)
        loss_perceptual = 0.0
        loss_mask = 0.0
        
        # Try to compute perceptual loss if possible
        try:
            loss_perceptual = self.perceptual_loss(output, target)
        except Exception as e:
            # If perceptual loss fails, just use L1
            loss_perceptual = loss_l1 * 0.0
        
        # Mask loss (if provided)
        if mask is not None:
            mask = mask.float()
            # Weighted loss on cloth region
            try:
                loss_mask = self.l1_loss(output * mask, target * mask)
            except:
                loss_mask = loss_l1 * 0.0
        
        # Make sure all components are tensors for proper gradient flow
        if not isinstance(loss_perceptual, torch.Tensor):
            loss_perceptual = torch.tensor(0.0, device=output.device, dtype=output.dtype)
        if not isinstance(loss_mask, torch.Tensor):
            loss_mask = torch.tensor(0.0, device=output.device, dtype=output.dtype)
        
        # Combined loss - weights ensure gradient flow
        total_loss = (
            self.l1_weight * loss_l1 +
            self.perceptual_weight * loss_perceptual +
            self.mask_weight * loss_mask
        )
        
        return total_loss, {
            'l1': loss_l1.item(),
            'perceptual': loss_perceptual.item() if isinstance(loss_perceptual, torch.Tensor) else 0.0,
            'mask': loss_mask.item() if isinstance(loss_mask, torch.Tensor) else 0.0
        }


def create_synthesizer_loss(device=DEVICE, **loss_weights):
    """Factory function to create loss function"""
    return SynthesizerLoss(device=device, **loss_weights)
