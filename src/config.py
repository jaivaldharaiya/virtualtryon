# src/config.py
import os
import torch

# ==================== DIRECTORY CONFIGURATION ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
PARENT_DIR = os.path.dirname(PROJECT_DIR)  # Go up one more level
DATA_DIR = os.path.join(PARENT_DIR, "Virtual tryon data")
CHECKPOINT_DIR = os.path.join(PROJECT_DIR, "checkpoints")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "outputs")
DEBUG_DIR = os.path.join(OUTPUT_DIR, "debug")

# Create directories if they don't exist
os.makedirs(CHECKPOINT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(DEBUG_DIR, exist_ok=True)

# Subdirectories in DATA_DIR
TRAIN_DIR = os.path.join(DATA_DIR, "train")
TEST_DIR = os.path.join(DATA_DIR, "test")

TRAIN_IMAGE_DIR = os.path.join(TRAIN_DIR, "image")
TRAIN_CLOTH_DIR = os.path.join(TRAIN_DIR, "cloth")
TRAIN_CLOTH_MASK_DIR = os.path.join(TRAIN_DIR, "cloth-mask")
TRAIN_POSE_DIR = os.path.join(TRAIN_DIR, "openpose_json")

TEST_IMAGE_DIR = os.path.join(TEST_DIR, "image")
TEST_CLOTH_DIR = os.path.join(TEST_DIR, "cloth")
TEST_CLOTH_MASK_DIR = os.path.join(TEST_DIR, "cloth-mask")
TEST_POSE_DIR = os.path.join(TEST_DIR, "openpose_json")

TRAIN_PAIRS_FILE = os.path.join(DATA_DIR, "train_pairs.txt")
TEST_PAIRS_FILE = os.path.join(DATA_DIR, "test_pairs.txt")

# ==================== IMAGE CONFIGURATION ====================
IMAGE_WIDTH = 768
IMAGE_HEIGHT = 1024

# ==================== DEVICE CONFIGURATION ====================
USE_CUDA = torch.cuda.is_available()
DEVICE = torch.device("cuda" if USE_CUDA else "cpu")
print(f"Using device: {DEVICE}")

# ==================== TRAINING CONFIGURATION ====================
BATCH_SIZE = 4
LEARNING_RATE = 0.001
NUM_EPOCHS = 20
VALIDATION_SPLIT = 0.1
RANDOM_SEED = 42

# ==================== MODEL CHECKPOINT PATHS ====================
CLOTH_SEGMENTATION_MODEL = os.path.join(CHECKPOINT_DIR, "cloth_segmentation_model.pth")
POSE_ESTIMATION_MODEL = "mediapipe"  # Using MediaPipe for pose
HUMAN_PARSING_MODEL = "deeplabv3_resnet50"
SYNTHESIZER_MODEL = os.path.join(CHECKPOINT_DIR, "image_synthesizer_model.pth")

# ==================== LOSS WEIGHTS ====================
LOSS_WEIGHTS = {
    "l1_weight": 1.0,
    "perceptual_weight": 0.1,
    "mask_weight": 0.5
}

# ==================== VISUALIZATION SETTINGS ====================
SAVE_INTERMEDIATE_OUTPUTS = True
VISUALIZATION_ALPHA = 0.5
DEBUG_VISUALIZATION = True

# ==================== DATA LOADER SETTINGS ====================
NUM_WORKERS = 4
PIN_MEMORY = True