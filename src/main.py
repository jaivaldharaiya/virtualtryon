#!/usr/bin/env python3
# src/main.py
"""
Main entry point for Virtual Try-On Pipeline
Handles both inference and training modes
"""

import argparse
import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import create_pipeline
from train import train_pipeline
from config import (
    DATA_DIR, OUTPUT_DIR, CHECKPOINT_DIR, 
    TRAIN_IMAGE_DIR, TRAIN_CLOTH_DIR, TRAIN_CLOTH_MASK_DIR,
    TEST_IMAGE_DIR, TEST_CLOTH_DIR,
    TRAIN_PAIRS_FILE, TEST_PAIRS_FILE
)


def run_inference(person_image, cloth_image, output_path=None, debug=False):
    """
    Run inference on a pair of images
    
    Args:
        person_image (str): Path to person image
        cloth_image (str): Path to cloth image
        output_path (str): Path to save output
        debug (bool): Enable debug mode
    """
    print("\n" + "="*70)
    print("VIRTUAL TRY-ON - INFERENCE MODE")
    print("="*70)
    
    # Validate input files
    if not os.path.exists(person_image):
        print(f"[ERROR] Person image not found: {person_image}")
        return False
    
    if not os.path.exists(cloth_image):
        print(f"[ERROR] Cloth image not found: {cloth_image}")
        return False
    
    print(f"\n[INFO] Person image: {person_image}")
    print(f"[INFO] Cloth image: {cloth_image}")
    
    # Create pipeline
    pipeline = create_pipeline(save_intermediate=True, debug=debug)
    
    # Run inference
    result = pipeline.run_inference(person_image, cloth_image, output_path=output_path)
    
    if result is None:
        print("\n[FAILED] Pipeline execution failed")
        return False
    
    if output_path is None:
        output_path = os.path.join(OUTPUT_DIR, "tryon_result.png")
    
    print(f"\n[SUCCESS] Virtual try-on completed!")
    print(f"[INFO] Output saved to: {output_path}")
    print(f"[INFO] Debug files saved to: {pipeline.run_debug_dir}")
    
    return True


def run_training(num_epochs=20, batch_size=4, learning_rate=0.001, debug=False):
    """
    Run training mode
    
    Args:
        num_epochs (int): Number of training epochs
        batch_size (int): Batch size for training
        learning_rate (float): Learning rate
        debug (bool): Enable debug mode
    """
    print("\n" + "="*70)
    print("VIRTUAL TRY-ON - TRAINING MODE")
    print("="*70)
    
    # Validate training data
    if not os.path.exists(TRAIN_PAIRS_FILE):
        print(f"[ERROR] Training pairs file not found: {TRAIN_PAIRS_FILE}")
        return False
    
    print(f"\n[INFO] Training data directory: {DATA_DIR}")
    print(f"[INFO] Pairs file: {TRAIN_PAIRS_FILE}")
    print(f"[INFO] Number of epochs: {num_epochs}")
    print(f"[INFO] Batch size: {batch_size}")
    print(f"[INFO] Learning rate: {learning_rate}")
    print(f"[INFO] Checkpoints will be saved to: {CHECKPOINT_DIR}")
    
    # Run training
    try:
        train_pipeline(
            train_pairs_file=TRAIN_PAIRS_FILE,
            train_image_dir=TRAIN_IMAGE_DIR,
            train_cloth_dir=TRAIN_CLOTH_DIR,
            train_cloth_mask_dir=TRAIN_CLOTH_MASK_DIR,
            num_epochs=num_epochs,
            batch_size=batch_size,
            learning_rate=learning_rate,
            checkpoint_dir=CHECKPOINT_DIR,
            debug=debug
        )
        print("\n[SUCCESS] Training completed!")
        return True
    except Exception as e:
        print(f"\n[ERROR] Training failed: {e}")
        if debug:
            import traceback
            traceback.print_exc()
        return False


def main():
    """Main entry point with argument parsing"""
    
    parser = argparse.ArgumentParser(
        description="Virtual Try-On Pipeline - Inference and Training"
    )
    
    # Mode selection
    subparsers = parser.add_subparsers(dest='mode', help='Pipeline mode (inference or train)')
    
    # Inference mode
    inference_parser = subparsers.add_parser('inference', help='Run inference on images')
    inference_parser.add_argument('person_image', type=str, help='Path to person image')
    inference_parser.add_argument('cloth_image', type=str, help='Path to cloth image')
    inference_parser.add_argument('-o', '--output', type=str, default=None, 
                                 help='Output image path (default: outputs/tryon_result.png)')
    inference_parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    # Training mode
    train_parser = subparsers.add_parser('train', help='Train the pipeline')
    train_parser.add_argument('--epochs', type=int, default=20, help='Number of training epochs (default: 20)')
    train_parser.add_argument('--batch-size', type=int, default=4, help='Batch size (default: 4)')
    train_parser.add_argument('--lr', '--learning-rate', type=float, default=0.001, help='Learning rate (default: 0.001)')
    train_parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    # Global options
    parser.add_argument('--version', action='version', version='VirtualTryOn v1.0')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Check if mode is provided
    if args.mode is None:
        parser.print_help()
        print("\n[INFO] Examples:")
        print("  Inference: python main.py inference /path/to/person.jpg /path/to/cloth.jpg")
        print("  Training:  python main.py train --epochs 20 --batch-size 4")
        sys.exit(0)
    
    # Execute mode
    if args.mode == 'inference':
        success = run_inference(
            person_image=args.person_image,
            cloth_image=args.cloth_image,
            output_path=args.output,
            debug=args.debug
        )
        sys.exit(0 if success else 1)
    
    elif args.mode == 'train':
        success = run_training(
            num_epochs=args.epochs,
            batch_size=args.batch_size,
            learning_rate=args.lr,
            debug=args.debug
        )
        sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
