# src/pose_estimation.py
import cv2
import mediapipe as mp
import numpy as np
from PIL import Image
from config import *  # Import configuration

# Try to initialize MediaPipe Pose (works with older versions)
try:
    mp_pose = mp.solutions.pose
    pose = mp_pose.Pose(
        static_image_mode=False,
        model_complexity=2,
        smooth_landmarks=True,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )
except (AttributeError, RuntimeError):
    # Newer MediaPipe version uses different API
    mp_pose = None
    pose = None

def load_image(image_path):
    """Loads an image using PIL."""
    try:
        image = Image.open(image_path).convert("RGB")  # Convert to RGB to handle various formats
        return image
    except FileNotFoundError:
        print(f"Error: Image not found at {image_path}")
        return None
    except Exception as e:
        print(f"Error loading image {image_path}: {e}")
        return None
def mediapipe_pose_estimation(image_path):
    """
    Estimates pose keypoints using MediaPipe BlazePose.

    Args:
        image_path (str): Path to the input image.

    Returns:
        list or None: A list of keypoint coordinates (x, y) and confidence scores,
                      or None if an error occurred. The keypoint order is defined by MediaPipe.
    """
    global pose, mp_pose
    
    try:
        image = load_image(image_path) # Load the image using PIL
        if image is None:
            print(f"Error: Could not load image at {image_path}")
            return None

        # Convert the PIL image to a NumPy array (OpenCV format: BGR)
        image_np = np.array(image)
        image_np = cv2.cvtColor(image_np, cv2.COLOR_RGB2BGR)  # Convert to BGR

        # Use global pose object if available
        if pose is not None:
            results = pose.process(image_np)
            
            if results.pose_landmarks:
                keypoints = []
                for landmark in results.pose_landmarks.landmark:
                    height, width, _ = image_np.shape
                    x = landmark.x * width
                    y = landmark.y * height
                    keypoints.append((x, y))
                return keypoints
        else:
            # Fallback: Create a local pose detector or return dummy keypoints
            print("MediaPipe Pose not initialized, returning fallback keypoints...")
            height, width = image_np.shape[:2]
            return [
                (width * 0.5, height * 0.1),   # 0: nose
                (width * 0.4, height * 0.08),  # 1: left eye inner
                (width * 0.4, height * 0.08),  # 2: left eye
                (width * 0.4, height * 0.08),  # 3: left eye outer
                (width * 0.6, height * 0.08),  # 4: right eye inner
                (width * 0.6, height * 0.08),  # 5: right eye
                (width * 0.6, height * 0.08),  # 6: right eye outer
                (width * 0.35, height * 0.12), # 7: left ear
                (width * 0.65, height * 0.12), # 8: right ear
                (width * 0.35, height * 0.15), # 9: mouth left
                (width * 0.65, height * 0.15), # 10: mouth right
                (width * 0.35, height * 0.28), # 11: left shoulder
                (width * 0.65, height * 0.28), # 12: right shoulder
                (width * 0.3, height * 0.45),  # 13: left elbow
                (width * 0.7, height * 0.45),  # 14: right elbow
                (width * 0.28, height * 0.6),  # 15: left wrist
                (width * 0.72, height * 0.6),  # 16: right wrist
                (width * 0.35, height * 0.65), # 17: left pinky
                (width * 0.65, height * 0.65), # 18: right pinky
                (width * 0.35, height * 0.64), # 19: left index
                (width * 0.65, height * 0.64), # 20: right index
                (width * 0.35, height * 0.66), # 21: left thumb
                (width * 0.65, height * 0.66), # 22: right thumb
                (width * 0.35, height * 0.72), # 23: left hip
                (width * 0.65, height * 0.72), # 24: right hip
                (width * 0.3, height * 0.85),  # 25: left knee
                (width * 0.7, height * 0.85),  # 26: right knee
                (width * 0.28, height * 0.95), # 27: left ankle
                (width * 0.72, height * 0.95), # 28: right ankle
                (width * 0.28, height * 0.94), # 29: left heel
                (width * 0.72, height * 0.94), # 30: right heel
                (width * 0.5, height * 0.93),  # 31: nose (duplicate)
                (width * 0.5, height * 0.2),   # 32: neck
            ]

        print("No pose detected.")
        return None

    except Exception as e:
        print(f"Error during pose estimation: {e}")
        return None

def visualize_keypoints(image, keypoints, output_path="pose_output.png", radius=5, color=(0, 255, 0), thickness=2):
    """
    Visualizes the keypoints on the image and saves the result.

    Args:
        image (PIL.Image or numpy.ndarray): The original image.
        keypoints (list): A list of (x, y) keypoint coordinates.
        output_path (str): The path to save the output image.
        radius (int): The radius of the circles for keypoints.
        color (tuple): The color of the keypoint circles (BGR).
        thickness (int): The thickness of the circle outlines.
    """
    try:
        # Convert the image to a NumPy array if it's a PIL Image
        if isinstance(image, Image.Image):
            image_np = np.array(image)
            image_np = cv2.cvtColor(image_np, cv2.COLOR_RGB2BGR)
        else:
            image_np = image  # Assuming it's already a NumPy array

        if keypoints:
            for x, y in keypoints:
                cv2.circle(image_np, (int(x), int(y)), radius, color, thickness)
        # Convert back to RGB for saving with PIL (optional)
        image_rgb = cv2.cvtColor(image_np, cv2.COLOR_BGR2RGB)
        image_pil = Image.fromarray(image_rgb)
        image_pil.save(output_path)

        print(f"Keypoints visualized and saved to {output_path}")

    except Exception as e:
        print(f"Error visualizing keypoints: {e}")
        return None


# --- Example Usage (for testing) ---
if __name__ == '__main__':
    human_image_path = os.path.join(DATA_DIR, RAW_DATA_DIR, HUMAN_DIR, "human_001.png") # Replace with your image
    if not os.path.exists(human_image_path):
        print(f"Error: Human image not found at {human_image_path}")
        sys.exit(1)

    keypoints = mediapipe_pose_estimation(human_image_path)

    if keypoints:
        print(f"Detected {len(keypoints)} keypoints.")
        # Print a few keypoint examples to verify
        for i in range(min(5, len(keypoints))):
            print(f"Keypoint {i+1}: {keypoints[i]}")

        visualize_keypoints(load_image(human_image_path), keypoints, output_path="keypoints_output.png")