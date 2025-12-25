# QUICKSTART GUIDE

## Setup (First Time Only)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Verify installation
python src/main.py --version
```

## Usage

### Run Virtual Try-On (Inference)

```bash
# Basic usage
python src/main.py inference person.jpg cloth.jpg

# With custom output path
python src/main.py inference person.jpg cloth.jpg -o output.jpg

# With debug visualizations (shows intermediate steps)
python src/main.py inference person.jpg cloth.jpg --debug
```

**Output:**
- Final image: `outputs/tryon_TIMESTAMP.png`
- Debug images: `outputs/debug/TIMESTAMP/`
  - `01_pose_estimation.png` - Detected body keypoints
  - `02_cloth_segmentation.png` - Segmented cloth
  - `03_warped_cloth.png` - Cloth fitted to body
  - `04_final_output.png` - Final result

### Train the Model

```bash
# Basic training
python src/main.py train

# Custom parameters
python src/main.py train --epochs 30 --batch-size 8 --lr 0.0005

# With debug output
python src/main.py train --epochs 20 --debug
```

**Requirements:**
- Training data in: `Virtual tryon data/train/`
- Pairs file: `Virtual tryon data/train_pairs.txt` (format: `person_id cloth_id`)
- Checkpoint saved to: `checkpoints/`

## Expected Data Structure

```
Virtual tryon data/
├── train_pairs.txt          # person_id cloth_id (one per line)
├── test_pairs.txt
├── train/
│   ├── image/               # person images (00001_00.jpg, etc.)
│   ├── cloth/               # cloth images
│   └── cloth-mask/          # cloth masks
└── test/
    ├── image/
    ├── cloth/
    └── cloth-mask/
```

## Example Commands

```bash
# Try-on with sample images
python src/main.py inference ~/data/person.jpg ~/data/shirt.jpg

# Train for 20 epochs with batch size 8
python src/main.py train --epochs 20 --batch-size 8

# Run inference with debug output
python src/main.py inference person.jpg cloth.jpg --debug -o my_output.jpg

# Help
python src/main.py --help
python src/main.py inference --help
python src/main.py train --help
```

## Configuration

Edit `src/config.py` for custom settings:

```python
# Image size
IMAGE_WIDTH = 768
IMAGE_HEIGHT = 1024

# Training settings
BATCH_SIZE = 4
LEARNING_RATE = 0.001
NUM_EPOCHS = 20

# Directories
DATA_DIR = "Virtual tryon data"  # Change if data is elsewhere
CHECKPOINT_DIR = "checkpoints"
OUTPUT_DIR = "outputs"
```

## Common Issues

### "Image not found"
- Check file paths are correct
- Use absolute paths if relative paths don't work

### Out of memory
- Reduce BATCH_SIZE in config.py
- Use smaller image dimensions

### Poor quality output
- Ensure good input images
- Improve cloth segmentation quality
- Train longer (more epochs)

### GPU not detected
- Check CUDA installation
- Falls back to CPU automatically

## Next Steps

1. Prepare your data in the correct structure
2. Run inference on sample images first
3. Fine-tune configuration as needed
4. Train on your dataset if needed
5. Check debug outputs for troubleshooting

---

**Need help?** Check PIPELINE_README.md for detailed documentation
