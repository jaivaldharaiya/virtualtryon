# Virtual Try-On Pipeline

A complete end-to-end virtual try-on system that uses pose estimation, cloth segmentation, cloth warping, and image synthesis to seamlessly place clothing onto a person.

## Overview

This pipeline performs the following steps:

1. **Pose Estimation**: Detects human body keypoints using MediaPipe
2. **Cloth Segmentation**: Segments the cloth from the background using DeepLabV3+
3. **Cloth Warping**: Warps the cloth to fit the person's body using Thin Plate Spline (TPS) transformation
4. **Image Synthesis**: Blends the warped cloth with the person image for final output

## Project Structure

```
VirtualTryOn/
├── src/
│   ├── main.py                 # Entry point for inference and training
│   ├── pipeline.py             # Main unified pipeline
│   ├── config.py               # Configuration settings
│   ├── pose_estimation.py      # Pose estimation module
│   ├── cloth_segmentation.py   # Cloth segmentation module
│   ├── cloth_warping.py        # Cloth warping module
│   ├── image_synthesizer.py    # Image synthesis and loss functions
│   ├── train.py                # Training module
│   └── utils.py                # Utility functions
├── checkpoints/                # Saved model checkpoints
├── outputs/                    # Output results
│   └── debug/                  # Debug visualizations
└── requirements.txt            # Python dependencies
```

## Installation

1. Clone the repository:
```bash
cd VirtualTryOn
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Verify installation:
```bash
python src/main.py --version
```

## Quick Start

### Inference Mode (Virtual Try-On)

Run virtual try-on with a person image and cloth image:

```bash
python src/main.py inference /path/to/person.jpg /path/to/cloth.jpg
```

Optional arguments:
```bash
python src/main.py inference /path/to/person.jpg /path/to/cloth.jpg \
    -o outputs/my_tryon.png \
    --debug
```

**Example:**
```bash
python src/main.py inference sample_person.jpg sample_cloth.jpg --debug
```

### Training Mode

Train the pipeline on your dataset:

```bash
python src/main.py train \
    --epochs 20 \
    --batch-size 4 \
    --lr 0.001 \
    --debug
```

**Expected structure for training data:**
```
Virtual tryon data/
├── train_pairs.txt          # Format: person_id cloth_id
├── test_pairs.txt           # Format: person_id cloth_id
├── train/
│   ├── image/               # Person images
│   ├── cloth/               # Cloth images
│   └── cloth-mask/          # Cloth masks
└── test/
    ├── image/
    ├── cloth/
    └── cloth-mask/
```

## Configuration

Edit `src/config.py` to customize settings:

```python
# Image dimensions
IMAGE_WIDTH = 768
IMAGE_HEIGHT = 1024

# Training parameters
BATCH_SIZE = 4
LEARNING_RATE = 0.001
NUM_EPOCHS = 20

# Loss weights
LOSS_WEIGHTS = {
    "l1": 1.0,
    "perceptual": 0.1,
    "mask": 0.5
}
```

## Module Details

### 1. Pose Estimation (`pose_estimation.py`)
- Uses MediaPipe BlazePose for keypoint detection
- Returns 33 keypoints for full body pose
- Key keypoints: shoulders (5,6), hips (11,12), wrists (9,10)

### 2. Cloth Segmentation (`cloth_segmentation.py`)
- Pre-trained DeepLabV3+ model
- Binary segmentation (cloth vs background)
- Supports fine-tuning on custom datasets

### 3. Cloth Warping (`cloth_warping.py`)
- Thin Plate Spline (TPS) based transformation
- Maps cloth to person's body using keypoints
- Fallback to affine transformation if TPS fails

### 4. Image Synthesis (`image_synthesizer.py`)
- Alpha blending for simple synthesis
- Poisson blending for seamless integration
- Perceptual loss for training
- Combined loss functions (L1 + Perceptual + Mask)

## Output Structure

After running inference, outputs are organized as:

```
outputs/
├── debug/
│   └── YYYYMMDD_HHMMSS/
│       ├── 01_pose_estimation.png      # Detected pose
│       ├── 02_cloth_segmentation.png   # Segmented cloth
│       ├── 03_warped_cloth.png         # Warped cloth
│       └── 04_final_output.png         # Final result
└── tryon_YYYYMMDD_HHMMSS.png          # Final output image
```

## Loss Functions

The pipeline uses combined losses for training:

- **L1 Loss**: Per-pixel reconstruction loss
- **Perceptual Loss**: Feature-level loss using VGG19
- **Mask Loss**: Weighted loss on cloth region

Total Loss = w_l1 × L1 + w_perceptual × Perceptual + w_mask × Mask

## Training Tips

1. **Data Preparation**:
   - Ensure aligned person-cloth pairs in `train_pairs.txt`
   - Resize all images to consistent dimensions (default: 768×1024)
   - Create accurate cloth masks

2. **Hyperparameters**:
   - Start with batch_size=4, lr=0.001
   - Use 20-50 epochs depending on dataset size
   - Monitor validation loss

3. **Model Checkpoints**:
   - Saved in `checkpoints/` directory
   - Best model: `model_best_TIMESTAMP.pth`
   - Periodic models: `model_epoch_N_TIMESTAMP.pth`

## API Usage (Python)

```python
from pipeline import create_pipeline

# Create pipeline
pipeline = create_pipeline(save_intermediate=True, debug=True)

# Run inference
output_image = pipeline.run_inference(
    person_image_path='person.jpg',
    cloth_image_path='cloth.jpg',
    output_path='output.jpg'
)
```

## Training API

```python
from train import train_pipeline

train_pipeline(
    train_pairs_file='train_pairs.txt',
    train_image_dir='train/image',
    train_cloth_dir='train/cloth',
    train_cloth_mask_dir='train/cloth-mask',
    num_epochs=20,
    batch_size=4,
    learning_rate=0.001,
    debug=True
)
```

## Device Management

The pipeline automatically:
- Detects CUDA availability
- Falls back to CPU if GPU unavailable
- Manages device placement

To force CPU:
```bash
# Modify config.py:
USE_CUDA = False
```

## Troubleshooting

### Out of Memory
- Reduce `BATCH_SIZE` in config.py
- Use smaller image dimensions

### Poor Try-On Results
- Ensure person and cloth are well-aligned
- Improve cloth segmentation mask quality
- Increase training epochs

### Slow Inference
- Check GPU utilization
- Reduce image dimensions
- Use pre-trained checkpoints

## Performance

Typical inference times (on GPU):
- Pose Estimation: ~100ms
- Cloth Segmentation: ~200ms
- Cloth Warping: ~150ms
- Image Synthesis: ~100ms
- **Total: ~550ms**

## Citation

If you use this pipeline in your research, please cite:

```bibtex
@article{virtualtryoncm,
  title={Virtual Try-On Pipeline},
  author={Your Name},
  year={2024}
}
```

## License

MIT License

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Submit a pull request

## Support

For issues and questions:
- Check the troubleshooting section
- Review debug outputs in `outputs/debug/`
- Enable `--debug` flag for verbose output

---

**Last Updated:** January 2024
**Version:** 1.0.0
