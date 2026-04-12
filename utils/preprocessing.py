"""Image preprocessing utilities."""
import cv2
import numpy as np
from typing import Tuple
import config


def resize_image(image: np.ndarray, size: int = config.IMAGE_SIZE) -> np.ndarray:
    """Resize image to fixed size."""
    return cv2.resize(image, (size, size))


def normalize_image(image: np.ndarray) -> np.ndarray:
    """
    Normalize image using ImageNet statistics.
    Expects RGB image with values in [0, 255].
    """
    # Convert to float and normalize to [0, 1]
    image = image.astype(np.float32) / 255.0
    
    # Apply normalization
    mean = np.array(config.NORMALIZE_MEAN, dtype=np.float32)
    std = np.array(config.NORMALIZE_STD, dtype=np.float32)
    
    image = (image - mean) / std
    return image


def preprocess_image(image: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Full preprocessing pipeline.
    Returns: original_resized, chain_region, pendant_region
    """
    # Ensure we have valid image
    if image is None or image.size == 0:
        raise ValueError("Invalid image provided")
    
    # Convert BGR to RGB if needed (OpenCV reads as BGR)
    if len(image.shape) == 3 and image.shape[2] == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # Resize to fixed size
    image = resize_image(image)
    
    # Split based on region ratios
    h = image.shape[0]
    chain_end = int(h * config.CHAIN_RATIO)
    
    chain_region = image[:chain_end, :]
    pendant_region = image[chain_end:, :]
    
    return image, chain_region, pendant_region


def prepare_for_model(image: np.ndarray) -> np.ndarray:
    """
    Prepare image for model input (normalize and add batch dimension).
    Expected input: RGB image with values in [0, 255]
    """
    # Normalize
    image = normalize_image(image)
    
    # Add batch dimension if needed
    if len(image.shape) == 3:
        image = np.expand_dims(image, 0)
    
    return image
