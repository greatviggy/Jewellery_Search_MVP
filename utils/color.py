
"""Color feature extraction using HSV histogram."""
import cv2
import numpy as np
import config


def get_color_histogram(image: np.ndarray) -> np.ndarray:
    """
    Extract normalized HSV histogram from image.
    
    Args:
        image: RGB image (values 0-255)
    
    Returns:
        Normalized histogram vector of shape (B*B*B,) where B is bins per channel
    """
    # Convert RGB to HSV
    image = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)
    
    # Calculate histograms for each channel
    bins = config.COLOR_HIST_BINS
    
    # H: 0-180 in OpenCV
    hist_h = cv2.calcHist([image], [0], None, [bins], [0, 180])
    # S: 0-255
    hist_s = cv2.calcHist([image], [1], None, [bins], [0, 256])
    # V: 0-255
    hist_v = cv2.calcHist([image], [2], None, [bins], [0, 256])
    
    # Concatenate and flatten
    histogram = np.concatenate([hist_h.flatten(), hist_s.flatten(), hist_v.flatten()])
    
    # Normalize (L2 normalization)
    histogram = histogram / (np.linalg.norm(histogram) + 1e-8)
    
    return histogram.astype(np.float32)


# Backward compatibility
def get_color(image):
    """Legacy function - use get_color_histogram() instead."""
    return get_color_histogram(image)
