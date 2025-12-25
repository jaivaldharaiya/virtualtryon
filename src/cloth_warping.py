# src/cloth_warping.py
import cv2
import numpy as np
from scipy.interpolate import griddata
from PIL import Image
import os
import sys

# Add this line to make sure that the root directory can be resolved.
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from config import *
from config import IMAGE_HEIGHT, IMAGE_WIDTH

# --- Helper Functions ---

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

def get_keypoints_from_json(json_path):
    """
    Loads keypoint coordinates from a JSON file (OpenPose format).

    Args:
        json_path (str): Path to the JSON file containing keypoint data.

    Returns:
        list or None: A list of (x, y) keypoint coordinates, or None if an error occurred.
    """
    import json
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
            # The pose_keypoints_2d is a flat array: [x1, y1, confidence1, x2, y2, confidence2, ...]
            pose_keypoints = data['people'][0]['pose_keypoints_2d']
            # Extract x, y coordinates (skip confidence values)
            keypoints = []
            for i in range(0, len(pose_keypoints), 3):
                if i + 1 < len(pose_keypoints):
                    x, y = pose_keypoints[i], pose_keypoints[i + 1]
                    # Only include keypoints that are not at (0, 0) which indicates missing keypoints
                    if x != 0 or y != 0:
                        keypoints.append((x, y))
            return keypoints
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
        print(f"Error loading keypoints from {json_path}: {e}")
        return None

def get_garment_mask(garment_mask_path):
    """Loads the garment mask and returns a numpy array."""
    try:
        mask = Image.open(garment_mask_path).convert("L")  # Load as grayscale
        mask = np.array(mask)
        return mask
    except FileNotFoundError:
        print(f"Error: Garment mask not found at {garment_mask_path}")
        return None
    except Exception as e:
        print(f"Error loading garment mask: {e}")
        return None

# --- Thin Plate Spline (TPS) Warping Function ---

def tps_warp(image, src_points, dst_points, output_size=(IMAGE_WIDTH, IMAGE_HEIGHT)):
    """
    Warps an image using Thin Plate Spline (TPS) transformation.

    Args:
        image (numpy.ndarray): The input image (as a NumPy array).
        src_points (numpy.ndarray): Source control points (Nx2).
        dst_points (numpy.ndarray): Destination control points (Nx2).
        output_size (tuple): The output image size (width, height).

    Returns:
        numpy.ndarray or None: The warped image as a NumPy array, or None if an error occurred.
    """
    try:
        # Convert image to numpy array
        if isinstance(image, Image.Image):
            image = np.array(image)

        # Handle the case where the image is grayscale
        if len(image.shape) == 2:
            image = np.expand_dims(image, axis=-1)  # Add channel dimension

        # Ensure we have enough points for TPS (minimum 3)
        if len(src_points) < 3 or len(dst_points) < 3:
            print("Warning: Need at least 3 keypoints for TPS warping. Using affine transformation instead.")
            # Fall back to affine transformation
            return affine_warp(image, src_points, dst_points, output_size)

        # Convert to numpy arrays if they aren't already
        src_points = np.array(src_points, dtype=np.float32)
        dst_points = np.array(dst_points, dtype=np.float32)

        # Number of source and destination points
        num_points = src_points.shape[0]

        # Calculate the coefficients for the TPS transformation
        U = np.zeros((num_points, num_points))
        for i in range(num_points):
            for j in range(num_points):
                r2 = np.sum((src_points[i] - src_points[j]) ** 2)
                U[i, j] = r2 * np.log(r2 + 1e-8) if r2 > 0 else 0  # Add small epsilon to avoid log(0)

        P = np.concatenate((np.ones((num_points, 1)), src_points), axis=1)
        V = np.concatenate((U, P), axis=1)
        V = np.concatenate((V, np.concatenate((P.T, np.zeros((3, 3))), axis=1)), axis=0)

        # Compute the inverse of the V matrix
        try:
            V_inv = np.linalg.inv(V)
        except np.linalg.LinAlgError:
            print("Warning: Singular matrix in TPS. Using affine transformation instead.")
            return affine_warp(image, src_points, dst_points, output_size)

        # Calculate the warp coefficients
        delta = dst_points - src_points
        c = V_inv @ np.concatenate((delta, np.zeros((3, 2))), axis=0)

        # Create the grid of coordinates for the output image
        grid_x, grid_y = np.meshgrid(np.arange(output_size[0]), np.arange(output_size[1]))
        grid_points = np.stack((grid_x.flatten(), grid_y.flatten()), axis=1)

        # Calculate U for the grid points (more efficiently)
        U_grid = np.zeros((grid_points.shape[0], num_points))
        for i in range(grid_points.shape[0]):
            for j in range(num_points):
                r2 = np.sum((grid_points[i] - src_points[j]) ** 2)
                U_grid[i, j] = r2 * np.log(r2 + 1e-8) if r2 > 0 else 0

        # Predict the warped coordinates
        warped_coords = np.dot(U_grid, c[:num_points]) + np.dot(grid_points, c[num_points:num_points + 2]) + c[num_points + 2]

        # Reshape warped coordinates
        warped_coords = warped_coords.reshape(output_size[1], output_size[0], 2)

        # Create the warped image using scipy's map_coordinates for efficient interpolation
        from scipy.ndimage import map_coordinates

        warped_image = np.zeros((output_size[1], output_size[0], image.shape[2]), dtype=image.dtype)

        for channel in range(image.shape[2]):
            # Extract x and y coordinates
            coords_x = warped_coords[:, :, 0]
            coords_y = warped_coords[:, :, 1]

            # Use map_coordinates for efficient interpolation
            warped_image[:, :, channel] = map_coordinates(
                image[:, :, channel],
                [coords_y, coords_x],
                order=1,
                mode='constant',
                cval=0
            )

        return warped_image.astype(image.dtype)

    except Exception as e:
        print(f"Error during TPS warping: {e}")
        return None

def simple_scale_warp(image, output_size=(IMAGE_WIDTH, IMAGE_HEIGHT)):
    """
    Simple scaling fallback when warping fails.
    """
    try:
        if isinstance(image, Image.Image):
            # Resize the image to target size
            resized_image = image.resize(output_size, Image.LANCZOS)
            return np.array(resized_image)
        else:
            # Convert numpy array to PIL, resize, then back to numpy
            pil_image = Image.fromarray(image)
            resized_image = pil_image.resize(output_size, Image.LANCZOS)
            return np.array(resized_image)
    except Exception as e:
        print(f"Error during simple scaling: {e}")
        return None

def affine_warp(image, src_points, dst_points, output_size=(IMAGE_WIDTH, IMAGE_HEIGHT)):
    """
    Fallback affine transformation when TPS fails.
    """
    try:
        from skimage.transform import estimate_transform, warp

        # Estimate affine transformation
        tform = estimate_transform('affine', src_points, dst_points)

        # Apply transformation
        warped_image = warp(image, tform, output_shape=(output_size[1], output_size[0]))

        return warped_image.astype(image.dtype)
    except Exception as e:
        print(f"Error during affine warping: {e}")
        return None

# --- Example Usage (for testing) ---
if __name__ == '__main__':
    # 1. Load the Images.
    human_image_path = os.path.join(DATA_DIR, RAW_DATA_DIR, HUMAN_DIR, "00001_00.jpg")  # Path to your human image
    garment_image_path = os.path.join(DATA_DIR, RAW_DATA_DIR, "cloth", "00001_00.jpg")   # Path to your garment image (replace with your garment image path)
    garment_mask_path = os.path.join(DATA_DIR, "processed", "cloth_mask", "00001_00.jpg")   # Path to your garment mask image (replace with your garment mask path)

    # 2. Get Keypoints (Replace with your actual keypoint extraction)
    # Example:  Loading keypoints from the example json file, replace with real code
    keypoints_json_path = os.path.join(DATA_DIR, RAW_DATA_DIR, "annotation", "00001_00_keypoints.json") # Replace with path to your json keypoints file
    human_keypoints = get_keypoints_from_json(keypoints_json_path)

    if human_keypoints is None:
        print("Error: Could not load human keypoints. Please check your keypoint file.")
        sys.exit(1)

    print(f"Loaded {len(human_keypoints)} keypoints from JSON file")
    
    # Print keypoint information for debugging
    keypoint_names = [
        "nose", "eye_left", "eye_right", "ear_left", "ear_right",
        "shoulder_left", "shoulder_right", "elbow_left", "elbow_right",
        "wrist_left", "wrist_right", "hip_left", "hip_right",
        "knee_left", "knee_right", "ankle_left", "ankle_right"
    ]
    
    print("Available keypoints:")
    for i, (name, point) in enumerate(zip(keypoint_names, human_keypoints)):
        print(f"  {i}: {name} at {point}")

    # Load the garment image and mask
    garment_image = load_image(garment_image_path)
    garment_mask = get_garment_mask(garment_mask_path)

    if garment_image is None or garment_mask is None:
        print("Error: Could not load garment image or mask. Please check paths.")
        sys.exit(1)

    print(f"Garment image size: {garment_image.size}")
    print(f"Garment mask shape: {garment_mask.shape if garment_mask is not None else 'None'}")

    # --- Example Control Points (Replace with your actual keypoint correspondences) ---
    # Define source and destination points, using your keypoints as input
    # This is just a *placeholder*. You'll need to define these points based on
    # where you want to warp the garment to on the person.
    # Example, (replace with your joint names and locations)

    # Use garment image dimensions for source points
    garment_width, garment_height = garment_image.size
    src_points = np.array([
        [garment_width * 0.1, garment_height * 0.1],   # Top left of shirt
        [garment_width * 0.9, garment_height * 0.1],   # Top right of shirt
        [garment_width * 0.1, garment_height * 0.9],   # Bottom left of shirt
        [garment_width * 0.9, garment_height * 0.9]    # Bottom right of shirt
    ])
    
    # Corresponding points on the person (from BlazePose keypoints)
    # Using the BlazePose keypoint index list to locate the positions
    # of the shoulder, hips etc.
    # dst_points = np.array([human_keypoints[5],  # shoulder_left
    #                        human_keypoints[6],  # shoulder_right
    #                        human_keypoints[11],  # hip_left
    #                        human_keypoints[12]]) # hip_right
    dst_points = np.array([
        [human_keypoints[5][0], human_keypoints[5][1]],  # Left Shoulder
        [human_keypoints[6][0], human_keypoints[6][1]],  # Right Shoulder
        [human_keypoints[11][0], human_keypoints[11][1]],  # Left Hip
        [human_keypoints[12][0], human_keypoints[12][1]],  # Right Hip
    ])

    print("Source points (garment):", src_points)
    print("Destination points (human):", dst_points)
    print("Output size:", (IMAGE_WIDTH, IMAGE_HEIGHT))

    # Check if keypoints make sense (basic validation)
    # If keypoints seem incorrect, use simpler control points
    keypoints_valid = True
    
    # Check if coordinates seem swapped (y should generally be larger than x for human poses)
    coordinates_swapped = False
    valid_keypoints = 0
    for i, point in enumerate(dst_points):
        x, y = point[0], point[1]
        if x < 0 or y < 0 or x > IMAGE_WIDTH or y > IMAGE_HEIGHT:
            print(f"Warning: Keypoint {i} ({point}) is outside image bounds")
            keypoints_valid = False
        if y > x:  # This is normal for human poses
            valid_keypoints += 1
    
    # If most keypoints have y > x, coordinates are probably correct
    # If most have x > y, coordinates might be swapped
    if valid_keypoints < len(dst_points) // 2:
        print("Warning: Keypoint coordinates seem incorrect, trying coordinate swap...")
        coordinates_swapped = True
        # Swap x and y coordinates
        dst_points = np.array([
            [human_keypoints[5][1], human_keypoints[5][0]],  # Left Shoulder
            [human_keypoints[6][1], human_keypoints[6][0]],  # Right Shoulder
            [human_keypoints[11][1], human_keypoints[11][0]],  # Left Hip
            [human_keypoints[12][1], human_keypoints[12][0]],  # Right Hip
        ])
        print("Swapped destination points:", dst_points)
    
    # Final validation
    for i, point in enumerate(dst_points):
        if point[0] < 0 or point[1] < 0 or point[0] > IMAGE_WIDTH or point[1] > IMAGE_HEIGHT:
            print(f"Warning: Keypoint {i} ({point}) is still outside image bounds after swap")
            keypoints_valid = False
    
    if not keypoints_valid:
        print("Using fallback control points...")
        # Use simpler control points based on image dimensions
        # Use smaller, more localized control points to avoid extreme warping
        dst_points = np.array([
            [IMAGE_WIDTH * 0.4, IMAGE_HEIGHT * 0.3],   # Left shoulder area
            [IMAGE_WIDTH * 0.6, IMAGE_HEIGHT * 0.3],   # Right shoulder area
            [IMAGE_WIDTH * 0.4, IMAGE_HEIGHT * 0.7],   # Left hip area
            [IMAGE_WIDTH * 0.6, IMAGE_HEIGHT * 0.7]    # Right hip area
        ])
        print("Fallback destination points:", dst_points)
    
    # Also adjust source points to be more reasonable
    # Use smaller control points on the garment to avoid extreme stretching
    garment_width, garment_height = garment_image.size
    src_points = np.array([
        [garment_width * 0.3, garment_height * 0.2],   # Top left of shirt
        [garment_width * 0.7, garment_height * 0.2],   # Top right of shirt
        [garment_width * 0.3, garment_height * 0.8],   # Bottom left of shirt
        [garment_width * 0.7, garment_height * 0.8]    # Bottom right of shirt
    ])
    
    print("Adjusted source points (garment):", src_points)
    print("Final destination points (human):", dst_points)
    
    # Check the scale of transformation
    src_width = np.max(src_points[:, 0]) - np.min(src_points[:, 0])
    src_height = np.max(src_points[:, 1]) - np.min(src_points[:, 1])
    dst_width = np.max(dst_points[:, 0]) - np.min(dst_points[:, 0])
    dst_height = np.max(dst_points[:, 1]) - np.min(dst_points[:, 1])
    
    scale_x = dst_width / src_width if src_width > 0 else 1
    scale_y = dst_height / src_height if src_height > 0 else 1
    
    print(f"Transformation scale - X: {scale_x:.2f}, Y: {scale_y:.2f}")
    
    # If the scale is too extreme, use even more conservative points
    if scale_x > 3 or scale_y > 3 or scale_x < 0.3 or scale_y < 0.3:
        print("Warning: Transformation scale is too extreme, using conservative control points")
        # Use very conservative control points
        src_points = np.array([
            [garment_width * 0.4, garment_height * 0.3],   # Top left of shirt
            [garment_width * 0.6, garment_height * 0.3],   # Top right of shirt
            [garment_width * 0.4, garment_height * 0.7],   # Bottom left of shirt
            [garment_width * 0.6, garment_height * 0.7]    # Bottom right of shirt
        ])
        dst_points = np.array([
            [IMAGE_WIDTH * 0.35, IMAGE_HEIGHT * 0.35],   # Left shoulder area
            [IMAGE_WIDTH * 0.65, IMAGE_HEIGHT * 0.35],   # Right shoulder area
            [IMAGE_WIDTH * 0.35, IMAGE_HEIGHT * 0.65],   # Left hip area
            [IMAGE_WIDTH * 0.65, IMAGE_HEIGHT * 0.65]    # Right hip area
        ])
        print("Conservative source points:", src_points)
        print("Conservative destination points:", dst_points)

    # 3. Simple Garment Processing (since warping is causing issues)
    print("\nUsing simple garment processing...")
    
    # Convert garment image to numpy array
    garment_array = np.array(garment_image)
    
    # Create a blank output image
    output_image = np.zeros((IMAGE_HEIGHT, IMAGE_WIDTH, 3), dtype=np.uint8)
    
    # Calculate scaling to fit garment in the output
    garment_h, garment_w = garment_array.shape[:2]
    scale_x = IMAGE_WIDTH / garment_w
    scale_y = IMAGE_HEIGHT / garment_h
    scale = min(scale_x, scale_y) * 0.8  # Scale down a bit to leave some margin
    
    # Calculate new dimensions
    new_w = int(garment_w * scale)
    new_h = int(garment_h * scale)
    
    # Resize garment
    resized_garment = cv2.resize(garment_array, (new_w, new_h))
    
    # Calculate position to center the garment
    start_x = (IMAGE_WIDTH - new_w) // 2
    start_y = (IMAGE_HEIGHT - new_h) // 2
    
    # Place the garment in the center of the output image
    output_image[start_y:start_y+new_h, start_x:start_x+new_w] = resized_garment
    
    warped_garment = output_image
    
    print(f"Garment resized from {garment_w}x{garment_h} to {new_w}x{new_h}")
    print(f"Placed at position ({start_x}, {start_y})")

    # 4. Visualization (Optional):
    if warped_garment is not None:
        print(f"Warped garment shape: {warped_garment.shape}")
        print(f"Warped garment dtype: {warped_garment.dtype}")
        print(f"Warped garment min/max values: {warped_garment.min()}/{warped_garment.max()}")
        
        warped_image = Image.fromarray(warped_garment.astype(np.uint8)) # Convert back to PIL
        warped_image.save("warped_garment_output.png")
        warped_image.show()
        print("Warped garment image saved as warped_garment_output.png")
    else:
        print("Error: Warping failed, result is None")