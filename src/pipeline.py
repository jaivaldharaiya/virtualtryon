# src/pipeline.py
"""
Unified Virtual Try-On Pipeline
Integrates pose estimation, cloth segmentation, cloth warping, and image synthesis
"""

import os
import sys
import json
import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
import torchvision.transforms as transforms
from datetime import datetime

# Add paths
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from config import (
    IMAGE_WIDTH, IMAGE_HEIGHT, DEVICE, CHECKPOINT_DIR, OUTPUT_DIR, DEBUG_DIR,
    CLOTH_SEGMENTATION_MODEL, SAVE_INTERMEDIATE_OUTPUTS, VISUALIZATION_ALPHA,
    USE_CUDA
)

# Import module functions
from pose_estimation import mediapipe_pose_estimation, visualize_keypoints
from cloth_segmentation import cloth_segmentation, create_model as create_segmentation_model, visualize_mask
from cloth_warping import tps_warp, simple_scale_warp, get_keypoints_from_json
from image_synthesizer import blend_images


class VirtualTryOnPipeline:
    """
    Complete virtual try-on pipeline combining all components
    """
    
    def __init__(self, save_intermediate=True, debug=False):
        """
        Initialize the pipeline
        
        Args:
            save_intermediate (bool): Save intermediate results for debugging
            debug (bool): Enable debug mode with verbose output
        """
        self.save_intermediate = save_intermediate
        self.debug = debug
        self.device = DEVICE
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Create run-specific debug directory
        if self.save_intermediate:
            self.run_debug_dir = os.path.join(DEBUG_DIR, self.timestamp)
            os.makedirs(self.run_debug_dir, exist_ok=True)
            if self.debug:
                print(f"[DEBUG] Created debug directory: {self.run_debug_dir}")
        
        # Load segmentation model once
        self.segmentation_model = self._load_segmentation_model()
        
    def _load_segmentation_model(self):
        """Load the cloth segmentation model"""
        try:
            model = create_segmentation_model(num_classes=2)
            if os.path.exists(CLOTH_SEGMENTATION_MODEL):
                model.load_state_dict(torch.load(CLOTH_SEGMENTATION_MODEL, map_location=self.device))
                if self.debug:
                    print(f"[DEBUG] Loaded segmentation model from {CLOTH_SEGMENTATION_MODEL}")
            model.to(self.device)
            model.eval()
            return model
        except Exception as e:
            print(f"[WARNING] Could not load segmentation model: {e}")
            return None
    
    def _save_debug_image(self, image, filename):
        """Save image to debug directory"""
        if not self.save_intermediate:
            return
        
        try:
            output_path = os.path.join(self.run_debug_dir, filename)
            if isinstance(image, Image.Image):
                image.save(output_path)
            elif isinstance(image, np.ndarray):
                if image.dtype != np.uint8:
                    image = (image * 255).astype(np.uint8) if image.max() <= 1.0 else image.astype(np.uint8)
                Image.fromarray(image).save(output_path)
            if self.debug:
                print(f"[DEBUG] Saved debug image: {output_path}")
        except Exception as e:
            print(f"[WARNING] Could not save debug image {filename}: {e}")
    
    def estimate_pose(self, person_image_path):
        """
        Step 1: Estimate human pose
        
        Args:
            person_image_path (str): Path to person image
            
        Returns:
            list: Keypoints as (x, y) coordinates
        """
        if self.debug:
            print(f"\n[STEP 1] Estimating pose from: {person_image_path}")
        
        try:
            keypoints = mediapipe_pose_estimation(person_image_path)
            
            if keypoints is None:
                print("[ERROR] Pose estimation failed")
                return None
            
            if self.debug:
                print(f"[DEBUG] Detected {len(keypoints)} keypoints")
            
            # Save pose visualization
            if self.save_intermediate:
                person_image = Image.open(person_image_path).convert("RGB")
                pose_viz_path = os.path.join(self.run_debug_dir, "01_pose_estimation.png")
                visualize_keypoints(person_image, keypoints, output_path=pose_viz_path)
                if self.debug:
                    print(f"[DEBUG] Saved pose visualization to {pose_viz_path}")
            
            return keypoints
            
        except Exception as e:
            print(f"[ERROR] Pose estimation error: {e}")
            return None
    
    def segment_cloth(self, cloth_image_path):
        """
        Step 2: Segment the cloth image
        
        Args:
            cloth_image_path (str): Path to cloth image
            
        Returns:
            tuple: (cloth_image, cloth_mask)
        """
        if self.debug:
            print(f"\n[STEP 2] Segmenting cloth from: {cloth_image_path}")
        
        try:
            # Load cloth image
            cloth_image = Image.open(cloth_image_path).convert("RGB")
            cloth_image = cloth_image.resize((IMAGE_WIDTH, IMAGE_HEIGHT), Image.LANCZOS)
            
            # Segment cloth
            if self.segmentation_model is not None:
                cloth_mask = cloth_segmentation(cloth_image_path, CLOTH_SEGMENTATION_MODEL)
            else:
                print("[WARNING] Segmentation model not available, using threshold-based segmentation")
                cloth_mask = self._threshold_segment(cloth_image)
            
            if cloth_mask is None:
                print("[ERROR] Cloth segmentation failed")
                return None, None
            
            # Resize mask to match image size
            cloth_mask = cloth_mask.resize((IMAGE_WIDTH, IMAGE_HEIGHT), Image.NEAREST)
            
            if self.debug:
                print("[DEBUG] Cloth segmentation completed")
            
            # Save segmentation visualization
            if self.save_intermediate:
                mask_viz = visualize_mask(cloth_image, cloth_mask, alpha=VISUALIZATION_ALPHA)
                self._save_debug_image(mask_viz, "02_cloth_segmentation.png")
            
            return cloth_image, cloth_mask
            
        except Exception as e:
            print(f"[ERROR] Cloth segmentation error: {e}")
            return None, None
    
    def _threshold_segment(self, cloth_image, threshold=128):
        """Fallback threshold-based segmentation"""
        try:
            # Convert to grayscale and apply threshold
            cloth_array = np.array(cloth_image)
            gray = cv2.cvtColor(cloth_array, cv2.COLOR_RGB2GRAY)
            _, mask = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)
            return Image.fromarray(mask)
        except Exception as e:
            print(f"[ERROR] Threshold segmentation failed: {e}")
            return None
    
    def warp_cloth(self, cloth_image, cloth_mask, person_image_path, keypoints):
        """
        Step 3: Warp cloth onto person using pose keypoints
        
        Args:
            cloth_image (PIL.Image): Cloth image
            cloth_mask (PIL.Image): Cloth mask
            person_image_path (str): Path to person image
            keypoints (list): Person pose keypoints
            
        Returns:
            np.ndarray: Warped cloth image
        """
        if self.debug:
            print(f"\n[STEP 3] Warping cloth onto person")
        
        try:
            cloth_array = np.array(cloth_image)
            
            # Define control points for warping
            # Source points: from cloth image corners and center
            garment_width, garment_height = cloth_image.size
            src_points = np.array([
                [garment_width * 0.3, garment_height * 0.2],   # Top left
                [garment_width * 0.7, garment_height * 0.2],   # Top right
                [garment_width * 0.3, garment_height * 0.8],   # Bottom left
                [garment_width * 0.7, garment_height * 0.8]    # Bottom right
            ], dtype=np.float32)
            
            # Destination points: from person keypoints (shoulders and hips)
            # Using MediaPipe keypoint indices: 11=left_hip, 12=right_hip, 5=left_shoulder, 6=right_shoulder
            try:
                dst_points = np.array([
                    keypoints[5],   # Left shoulder
                    keypoints[6],   # Right shoulder
                    keypoints[11],  # Left hip
                    keypoints[12]   # Right hip
                ], dtype=np.float32)
            except (IndexError, TypeError):
                print("[WARNING] Could not extract shoulder/hip keypoints, using fallback points")
                dst_points = np.array([
                    [IMAGE_WIDTH * 0.3, IMAGE_HEIGHT * 0.3],
                    [IMAGE_WIDTH * 0.7, IMAGE_HEIGHT * 0.3],
                    [IMAGE_WIDTH * 0.3, IMAGE_HEIGHT * 0.7],
                    [IMAGE_WIDTH * 0.7, IMAGE_HEIGHT * 0.7]
                ], dtype=np.float32)
            
            if self.debug:
                print(f"[DEBUG] Source points shape: {src_points.shape}")
                print(f"[DEBUG] Destination points shape: {dst_points.shape}")
            
            # Apply TPS warping
            warped_cloth = tps_warp(cloth_array, src_points, dst_points, 
                                   output_size=(IMAGE_WIDTH, IMAGE_HEIGHT))
            
            if warped_cloth is None:
                print("[WARNING] TPS warping failed, using simple scaling")
                warped_cloth = simple_scale_warp(cloth_image, (IMAGE_WIDTH, IMAGE_HEIGHT))
            
            if self.debug:
                print(f"[DEBUG] Warped cloth shape: {warped_cloth.shape}")
            
            # Save warped cloth
            if self.save_intermediate:
                self._save_debug_image(warped_cloth, "03_warped_cloth.png")
            
            return warped_cloth
            
        except Exception as e:
            print(f"[ERROR] Cloth warping error: {e}")
            return None
    
    def synthesize_output(self, person_image_path, warped_cloth):
        """
        Step 4: Synthesize final output by blending warped cloth with person
        
        Args:
            person_image_path (str): Path to person image
            warped_cloth (np.ndarray): Warped cloth image
            
        Returns:
            PIL.Image: Final synthetic image
        """
        if self.debug:
            print(f"\n[STEP 4] Synthesizing final output")
        
        try:
            # Load and resize person image
            person_image = Image.open(person_image_path).convert("RGB")
            person_image = person_image.resize((IMAGE_WIDTH, IMAGE_HEIGHT), Image.LANCZOS)
            
            # Blend warped cloth with person image
            output_image = blend_images(person_image, warped_cloth, alpha=0.7)
            
            if self.debug:
                print("[DEBUG] Image synthesis completed")
            
            # Save output
            if self.save_intermediate:
                self._save_debug_image(output_image, "04_final_output.png")
            
            return output_image
            
        except Exception as e:
            print(f"[ERROR] Output synthesis error: {e}")
            return None
    
    def run_inference(self, person_image_path, cloth_image_path, output_path=None):
        """
        Run complete pipeline for inference
        
        Args:
            person_image_path (str): Path to person image
            cloth_image_path (str): Path to cloth image
            output_path (str): Path to save output image
            
        Returns:
            PIL.Image: Final try-on result
        """
        if self.debug:
            print("\n" + "="*60)
            print("STARTING VIRTUAL TRY-ON PIPELINE")
            print(f"Person image: {person_image_path}")
            print(f"Cloth image: {cloth_image_path}")
            print("="*60)
        
        # Step 1: Pose Estimation
        keypoints = self.estimate_pose(person_image_path)
        if keypoints is None:
            print("[FATAL] Pose estimation failed")
            return None
        
        # Step 2: Cloth Segmentation
        cloth_image, cloth_mask = self.segment_cloth(cloth_image_path)
        if cloth_image is None or cloth_mask is None:
            print("[FATAL] Cloth segmentation failed")
            return None
        
        # Step 3: Cloth Warping
        warped_cloth = self.warp_cloth(cloth_image, cloth_mask, person_image_path, keypoints)
        if warped_cloth is None:
            print("[FATAL] Cloth warping failed")
            return None
        
        # Step 4: Output Synthesis
        output_image = self.synthesize_output(person_image_path, warped_cloth)
        if output_image is None:
            print("[FATAL] Output synthesis failed")
            return None
        
        # Save final output
        if output_path is None:
            output_path = os.path.join(OUTPUT_DIR, f"tryon_{self.timestamp}.png")
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        output_image.save(output_path)
        
        if self.debug:
            print(f"\n[SUCCESS] Final output saved to: {output_path}")
            print("="*60 + "\n")
        
        return output_image


def create_pipeline(save_intermediate=True, debug=False):
    """Factory function to create pipeline instance"""
    return VirtualTryOnPipeline(save_intermediate=save_intermediate, debug=debug)
