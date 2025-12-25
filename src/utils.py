# src/utils.py
"""
Utility functions for Virtual Try-On Pipeline
"""

import os
import torch
import numpy as np
from PIL import Image
import cv2


def load_checkpoint(checkpoint_path, model, optimizer=None, device='cpu'):
    """
    Load model checkpoint
    
    Args:
        checkpoint_path (str): Path to checkpoint
        model: Model instance
        optimizer: Optimizer instance (optional)
        device: Device to load on
        
    Returns:
        dict: Checkpoint dictionary
    """
    if not os.path.exists(checkpoint_path):
        print(f"[WARNING] Checkpoint not found: {checkpoint_path}")
        return None
    
    try:
        checkpoint = torch.load(checkpoint_path, map_location=device)
        model.load_state_dict(checkpoint['model_state_dict'])
        
        if optimizer is not None and 'optimizer_state_dict' in checkpoint:
            optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        
        print(f"[INFO] Loaded checkpoint from: {checkpoint_path}")
        return checkpoint
    except Exception as e:
        print(f"[ERROR] Failed to load checkpoint: {e}")
        return None


def save_checkpoint(checkpoint_path, model, optimizer=None, epoch=0, loss=0.0):
    """
    Save model checkpoint
    
    Args:
        checkpoint_path (str): Path to save checkpoint
        model: Model instance
        optimizer: Optimizer instance (optional)
        epoch (int): Current epoch
        loss (float): Current loss
    """
    try:
        checkpoint = {
            'epoch': epoch,
            'model_state_dict': model.state_dict(),
            'loss': loss
        }
        
        if optimizer is not None:
            checkpoint['optimizer_state_dict'] = optimizer.state_dict()
        
        os.makedirs(os.path.dirname(checkpoint_path), exist_ok=True)
        torch.save(checkpoint, checkpoint_path)
        print(f"[INFO] Saved checkpoint to: {checkpoint_path}")
    except Exception as e:
        print(f"[ERROR] Failed to save checkpoint: {e}")


def resize_image(image_path, size=(768, 1024), save_path=None):
    """
    Resize image to target size
    
    Args:
        image_path (str): Path to image
        size (tuple): Target size (width, height)
        save_path (str): Path to save resized image (optional)
        
    Returns:
        PIL.Image: Resized image
    """
    try:
        image = Image.open(image_path).convert('RGB')
        resized = image.resize(size, Image.LANCZOS)
        
        if save_path is not None:
            resized.save(save_path)
            print(f"[INFO] Saved resized image to: {save_path}")
        
        return resized
    except Exception as e:
        print(f"[ERROR] Failed to resize image: {e}")
        return None


def create_mask_from_image(image_path, threshold=128, save_path=None):
    """
    Create binary mask from image
    
    Args:
        image_path (str): Path to image
        threshold (int): Threshold value
        save_path (str): Path to save mask (optional)
        
    Returns:
        PIL.Image: Binary mask image
    """
    try:
        image = Image.open(image_path).convert('L')
        mask = image.point(lambda x: 255 if x > threshold else 0, '1')
        mask_array = np.array(mask) * 255
        mask_image = Image.fromarray(mask_array.astype(np.uint8))
        
        if save_path is not None:
            mask_image.save(save_path)
            print(f"[INFO] Saved mask to: {save_path}")
        
        return mask_image
    except Exception as e:
        print(f"[ERROR] Failed to create mask: {e}")
        return None


def overlay_images(base_image, overlay_image, alpha=0.5, position=(0, 0)):
    """
    Overlay one image on another
    
    Args:
        base_image (PIL.Image or np.ndarray): Base image
        overlay_image (PIL.Image or np.ndarray): Overlay image
        alpha (float): Transparency (0-1)
        position (tuple): Position to place overlay (x, y)
        
    Returns:
        PIL.Image: Overlaid image
    """
    try:
        # Convert to numpy arrays
        if isinstance(base_image, Image.Image):
            base = np.array(base_image)
        else:
            base = base_image
        
        if isinstance(overlay_image, Image.Image):
            overlay = np.array(overlay_image)
        else:
            overlay = overlay_image
        
        # Ensure same size
        if base.shape != overlay.shape:
            overlay = cv2.resize(overlay, (base.shape[1], base.shape[0]))
        
        # Blend images
        result = cv2.addWeighted(base, 1 - alpha, overlay, alpha, 0)
        
        return Image.fromarray(result.astype(np.uint8))
    except Exception as e:
        print(f"[ERROR] Failed to overlay images: {e}")
        return None


def pad_image(image, target_size=(768, 1024), fill_color=(0, 0, 0)):
    """
    Pad image to target size
    
    Args:
        image (PIL.Image): Input image
        target_size (tuple): Target size (width, height)
        fill_color (tuple): Padding color (RGB)
        
    Returns:
        PIL.Image: Padded image
    """
    try:
        # Create new image with target size
        padded = Image.new('RGB', target_size, fill_color)
        
        # Calculate position to center original image
        x = (target_size[0] - image.width) // 2
        y = (target_size[1] - image.height) // 2
        
        # Paste original image
        padded.paste(image, (x, y))
        
        return padded
    except Exception as e:
        print(f"[ERROR] Failed to pad image: {e}")
        return None


def batch_resize_images(input_dir, output_dir, size=(768, 1024)):
    """
    Batch resize all images in a directory
    
    Args:
        input_dir (str): Input directory
        output_dir (str): Output directory
        size (tuple): Target size (width, height)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    for filename in os.listdir(input_dir):
        if filename.endswith(('.jpg', '.jpeg', '.png', '.JPG', '.PNG')):
            input_path = os.path.join(input_dir, filename)
            output_path = os.path.join(output_dir, filename)
            
            try:
                image = Image.open(input_path).convert('RGB')
                resized = image.resize(size, Image.LANCZOS)
                resized.save(output_path)
                print(f"[OK] {filename}")
            except Exception as e:
                print(f"[ERROR] {filename}: {e}")


def get_image_files(directory, extensions=('.jpg', '.jpeg', '.png')):
    """
    Get all image files in directory
    
    Args:
        directory (str): Directory path
        extensions (tuple): Valid extensions
        
    Returns:
        list: List of image file paths
    """
    images = []
    for filename in os.listdir(directory):
        if filename.lower().endswith(extensions):
            images.append(os.path.join(directory, filename))
    return sorted(images)


def compute_iou(mask1, mask2):
    """
    Compute Intersection over Union (IoU) between two masks
    
    Args:
        mask1 (np.ndarray): First mask
        mask2 (np.ndarray): Second mask
        
    Returns:
        float: IoU value (0-1)
    """
    try:
        mask1 = np.array(mask1) > 0
        mask2 = np.array(mask2) > 0
        
        intersection = np.logical_and(mask1, mask2).sum()
        union = np.logical_or(mask1, mask2).sum()
        
        if union == 0:
            return 0.0
        
        return intersection / union
    except Exception as e:
        print(f"[ERROR] Failed to compute IoU: {e}")
        return 0.0
