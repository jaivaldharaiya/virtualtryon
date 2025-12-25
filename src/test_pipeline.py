#!/usr/bin/env python3
# src/test_pipeline.py
"""
Test script to verify the pipeline installation and functionality
"""

import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def test_imports():
    """Test if all required modules can be imported"""
    print("\n" + "="*70)
    print("TESTING IMPORTS")
    print("="*70)
    
    modules = [
        'torch',
        'torchvision',
        'cv2',
        'numpy',
        'PIL',
        'mediapipe',
        'scipy',
    ]
    
    failed = []
    for module in modules:
        try:
            __import__(module)
            print(f"✅ {module}")
        except ImportError as e:
            print(f"❌ {module}: {e}")
            failed.append(module)
    
    if failed:
        print(f"\n⚠️  {len(failed)} module(s) failed to import")
        print("Run: pip install -r requirements.txt")
        return False
    else:
        print("\n✅ All modules imported successfully!")
        return True


def test_local_imports():
    """Test if local modules can be imported"""
    print("\n" + "="*70)
    print("TESTING LOCAL MODULES")
    print("="*70)
    
    try:
        from config import DEVICE, IMAGE_WIDTH, IMAGE_HEIGHT
        print(f"✅ config.py")
        print(f"   Device: {DEVICE}")
        print(f"   Image size: {IMAGE_WIDTH}x{IMAGE_HEIGHT}")
    except Exception as e:
        print(f"❌ config.py: {e}")
        return False
    
    try:
        from pipeline import create_pipeline
        print(f"✅ pipeline.py")
    except Exception as e:
        print(f"❌ pipeline.py: {e}")
        return False
    
    try:
        from pose_estimation import mediapipe_pose_estimation
        print(f"✅ pose_estimation.py")
    except Exception as e:
        print(f"❌ pose_estimation.py: {e}")
        return False
    
    try:
        from cloth_segmentation import cloth_segmentation
        print(f"✅ cloth_segmentation.py")
    except Exception as e:
        print(f"❌ cloth_segmentation.py: {e}")
        return False
    
    try:
        from cloth_warping import tps_warp
        print(f"✅ cloth_warping.py")
    except Exception as e:
        print(f"❌ cloth_warping.py: {e}")
        return False
    
    try:
        from image_synthesizer import blend_images
        print(f"✅ image_synthesizer.py")
    except Exception as e:
        print(f"❌ image_synthesizer.py: {e}")
        return False
    
    try:
        from train import VirtualTryOnDataset
        print(f"✅ train.py")
    except Exception as e:
        print(f"❌ train.py: {e}")
        return False
    
    try:
        from utils import load_checkpoint, save_checkpoint
        print(f"✅ utils.py")
    except Exception as e:
        print(f"❌ utils.py: {e}")
        return False
    
    print("\n✅ All local modules imported successfully!")
    return True


def test_pipeline_creation():
    """Test if pipeline can be instantiated"""
    print("\n" + "="*70)
    print("TESTING PIPELINE CREATION")
    print("="*70)
    
    try:
        from pipeline import create_pipeline
        pipeline = create_pipeline(save_intermediate=True, debug=False)
        print(f"✅ Pipeline created successfully")
        print(f"   Debug directory: {pipeline.run_debug_dir}")
        return True
    except Exception as e:
        print(f"❌ Pipeline creation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_data_paths():
    """Test if data paths exist"""
    print("\n" + "="*70)
    print("TESTING DATA PATHS")
    print("="*70)
    
    from config import (
        DATA_DIR, TRAIN_DIR, TEST_DIR,
        TRAIN_PAIRS_FILE, TEST_PAIRS_FILE
    )
    
    paths = {
        'Data directory': DATA_DIR,
        'Train directory': TRAIN_DIR,
        'Test directory': TEST_DIR,
        'Train pairs file': TRAIN_PAIRS_FILE,
        'Test pairs file': TEST_PAIRS_FILE,
    }
    
    all_exist = True
    for name, path in paths.items():
        exists = os.path.exists(path)
        status = "✅" if exists else "❌"
        print(f"{status} {name}: {path}")
        if not exists:
            all_exist = False
    
    if not all_exist:
        print("\n⚠️  Some data paths are missing")
        print("Make sure 'Virtual tryon data' directory exists with proper structure")
    else:
        print("\n✅ All data paths exist!")
    
    return all_exist


def test_gpu():
    """Test GPU availability"""
    print("\n" + "="*70)
    print("TESTING GPU AVAILABILITY")
    print("="*70)
    
    try:
        import torch
        if torch.cuda.is_available():
            print(f"✅ GPU detected!")
            print(f"   Device: {torch.cuda.get_device_name(0)}")
            print(f"   CUDA version: {torch.version.cuda}")
            print(f"   Available memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f}GB")
        else:
            print(f"⚠️  No GPU detected (will use CPU)")
            print(f"   PyTorch version: {torch.__version__}")
        return True
    except Exception as e:
        print(f"⚠️  GPU check failed: {e}")
        return True  # Not critical


def main():
    """Run all tests"""
    print("\n" + "="*70)
    print("VIRTUAL TRY-ON PIPELINE - INSTALLATION TEST")
    print("="*70)
    
    tests = [
        ("Imports", test_imports),
        ("Local Modules", test_local_imports),
        ("Pipeline Creation", test_pipeline_creation),
        ("Data Paths", test_data_paths),
        ("GPU/CUDA", test_gpu),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ Test '{name}' crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Pipeline is ready to use.")
        print("\nNext steps:")
        print("1. Prepare your person and cloth images")
        print("2. Run: python main.py inference person.jpg cloth.jpg")
        print("3. Or train: python main.py train --epochs 20")
        return 0
    else:
        print(f"\n⚠️  Some tests failed. Please check the errors above.")
        print("Common issues:")
        print("- Missing dependencies: pip install -r requirements.txt")
        print("- Missing data: Ensure 'Virtual tryon data' directory exists")
        print("- GPU issues: Install proper CUDA drivers")
        return 1


if __name__ == '__main__':
    sys.exit(main())
