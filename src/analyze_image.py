#!/usr/bin/env python3
"""
Script to analyze the warped image and understand why it's mostly black
"""
import cv2
import numpy as np
from PIL import Image
import os

def analyze_image(image_path):
    """
    Analyze an image to understand its content
    """
    # Load image
    if not os.path.exists(image_path):
        print(f"Error: Image {image_path} not found")
        return
    
    # Try different methods to load the image
    try:
        # Method 1: PIL
        pil_image = Image.open(image_path)
        print(f"PIL Image mode: {pil_image.mode}")
        print(f"PIL Image size: {pil_image.size}")
        
        # Convert to numpy array
        img_array = np.array(pil_image)
        print(f"Image shape: {img_array.shape}")
        print(f"Image dtype: {img_array.dtype}")
        
    except Exception as e:
        print(f"Error loading with PIL: {e}")
        try:
            # Method 2: OpenCV
            img_array = cv2.imread(image_path)
            if img_array is None:
                print("Error: OpenCV could not load the image")
                return
            print(f"OpenCV Image shape: {img_array.shape}")
            print(f"OpenCV Image dtype: {img_array.dtype}")
        except Exception as e2:
            print(f"Error loading with OpenCV: {e2}")
            return
    
    # Analyze pixel values
    print(f"\nPixel value analysis:")
    print(f"Min value: {img_array.min()}")
    print(f"Max value: {img_array.max()}")
    print(f"Mean value: {img_array.mean():.2f}")
    print(f"Std value: {img_array.std():.2f}")
    
    # Count non-zero pixels
    if len(img_array.shape) == 3:
        # Color image
        non_zero_pixels = np.count_nonzero(img_array)
        total_pixels = img_array.shape[0] * img_array.shape[1] * img_array.shape[2]
        non_zero_percentage = (non_zero_pixels / total_pixels) * 100
        print(f"Non-zero pixels: {non_zero_pixels}/{total_pixels} ({non_zero_percentage:.2f}%)")
        
        # Analyze each channel
        for i, channel in enumerate(['Red', 'Green', 'Blue']):
            channel_data = img_array[:, :, i]
            print(f"{channel} channel - Min: {channel_data.min()}, Max: {channel_data.max()}, Mean: {channel_data.mean():.2f}")
            
            # Count non-zero pixels in this channel
            non_zero = np.count_nonzero(channel_data)
            total = channel_data.size
            percentage = (non_zero / total) * 100
            print(f"{channel} channel - Non-zero: {non_zero}/{total} ({percentage:.2f}%)")
            
            # Count pixels with values > 10 (to avoid very dark pixels)
            bright_pixels = np.sum(channel_data > 10)
            bright_percentage = (bright_pixels / total) * 100
            print(f"{channel} channel - Bright pixels (>10): {bright_pixels}/{total} ({bright_percentage:.2f}%)")
    else:
        # Grayscale image
        non_zero_pixels = np.count_nonzero(img_array)
        total_pixels = img_array.size
        non_zero_percentage = (non_zero_pixels / total_pixels) * 100
        print(f"Non-zero pixels: {non_zero_pixels}/{total_pixels} ({non_zero_percentage:.2f}%)")
        
        # Count bright pixels
        bright_pixels = np.sum(img_array > 10)
        bright_percentage = (bright_pixels / total_pixels) * 100
        print(f"Bright pixels (>10): {bright_pixels}/{total_pixels} ({bright_percentage:.2f}%)")
    
    # Show a small sample of the image
    print(f"\nSample of pixel values (top-left 10x10 region):")
    if len(img_array.shape) == 3:
        sample = img_array[:10, :10, :]
        print(f"Shape: {sample.shape}")
        print("Values:")
        for i in range(min(5, sample.shape[0])):
            for j in range(min(5, sample.shape[1])):
                print(f"  [{i},{j}]: RGB{sample[i,j]}")
    else:
        sample = img_array[:10, :10]
        print(f"Shape: {sample.shape}")
        print("Values:")
        for i in range(min(5, sample.shape[0])):
            for j in range(min(5, sample.shape[1])):
                print(f"  [{i},{j}]: {sample[i,j]}")
    
    # Check for edge cases
    print(f"\nEdge case analysis:")
    if len(img_array.shape) == 3:
        # Check if all channels are identical (grayscale in RGB format)
        if np.array_equal(img_array[:, :, 0], img_array[:, :, 1]) and np.array_equal(img_array[:, :, 1], img_array[:, :, 2]):
            print("All RGB channels are identical (grayscale image)")
        
        # Check if image is mostly one color
        for i, channel in enumerate(['Red', 'Green', 'Blue']):
            unique_values = np.unique(img_array[:, :, i])
            if len(unique_values) < 10:
                print(f"{channel} channel has only {len(unique_values)} unique values: {unique_values}")
    else:
        unique_values = np.unique(img_array)
        if len(unique_values) < 10:
            print(f"Image has only {len(unique_values)} unique values: {unique_values}")

if __name__ == '__main__':
    # Analyze the warped image
    print("="*50)
    print("ANALYZING WARPED GARMENT IMAGE")
    print("="*50)
    analyze_image('warped_garment_output.png')
    
    # Also analyze the original garment image for comparison
    print("\n" + "="*50)
    print("ANALYZING ORIGINAL GARMENT IMAGE")
    print("="*50)
    analyze_image('data/raw/cloth/00001_00.jpg') 