#!/usr/bin/env python3
"""
Debug script to visualize keypoints on the human image
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os
import sys
import json

# Add this line to make sure that the root directory can be resolved.
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from config import *

def get_keypoints_from_json(json_path):
    """
    Loads keypoint coordinates from a JSON file (OpenPose format).
    """
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
            pose_keypoints = data['people'][0]['pose_keypoints_2d']
            keypoints = []
            for i in range(0, len(pose_keypoints), 3):
                if i + 1 < len(pose_keypoints):
                    x, y = pose_keypoints[i], pose_keypoints[i + 1]
                    if x != 0 or y != 0:
                        keypoints.append((x, y))
            return keypoints
    except Exception as e:
        print(f"Error loading keypoints from {json_path}: {e}")
        return None

def visualize_keypoints(image_path, keypoints, output_path="keypoints_visualization.png"):
    """
    Visualize keypoints on the image
    """
    # Load image
    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    
    # Keypoint names
    keypoint_names = [
        "nose", "eye_left", "eye_right", "ear_left", "ear_right",
        "shoulder_left", "shoulder_right", "elbow_left", "elbow_right",
        "wrist_left", "wrist_right", "hip_left", "hip_right",
        "knee_left", "knee_right", "ankle_left", "ankle_right"
    ]
    
    # Draw keypoints
    for i, (name, point) in enumerate(zip(keypoint_names, keypoints)):
        x, y = int(point[0]), int(point[1])
        
        # Draw circle
        draw.ellipse([x-5, y-5, x+5, y+5], fill='red', outline='white')
        
        # Draw label
        try:
            # Try to use a default font
            draw.text((x+10, y-10), f"{i}:{name}", fill='white')
        except:
            # Fallback without font
            draw.text((x+10, y-10), f"{i}", fill='white')
    
    # Save the image
    image.save(output_path)
    print(f"Keypoints visualization saved as {output_path}")
    
    # Show image info
    print(f"Image size: {image.size}")
    print(f"Number of keypoints: {len(keypoints)}")
    
    return image

if __name__ == '__main__':
    # Load keypoints
    keypoints_json_path = os.path.join(DATA_DIR, RAW_DATA_DIR, "annotation", "00001_00_keypoints.json")
    human_image_path = os.path.join(DATA_DIR, RAW_DATA_DIR, HUMAN_DIR, "00001_00.jpg")
    
    keypoints = get_keypoints_from_json(keypoints_json_path)
    if keypoints is None:
        print("Error: Could not load keypoints")
        sys.exit(1)
    
    print("Keypoints loaded:")
    keypoint_names = [
        "nose", "eye_left", "eye_right", "ear_left", "ear_right",
        "shoulder_left", "shoulder_right", "elbow_left", "elbow_right",
        "wrist_left", "wrist_right", "hip_left", "hip_right",
        "knee_left", "knee_right", "ankle_left", "ankle_right"
    ]
    
    for i, (name, point) in enumerate(zip(keypoint_names, keypoints)):
        print(f"  {i}: {name} at {point}")
    
    # Visualize keypoints
    visualize_keypoints(human_image_path, keypoints) 