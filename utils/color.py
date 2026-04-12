
"""Color feature extraction using LAB color space (improved for jewelry)."""
import cv2
import numpy as np
import config


def get_color_histogram(image: np.ndarray) -> np.ndarray:
    """
    Extract normalized LAB color histogram from image.
    LAB is perceptually uniform and better at distinguishing jewelry colors.
    
    Args:
        image: RGB image (values 0-255)
    
    Returns:
        Normalized histogram vector of shape (B*B*B,) where B is bins per channel
    """
    # Convert RGB to LAB (perceptually uniform, better for metals)
    image = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
    
    # Calculate histograms for each channel
    bins = config.COLOR_HIST_BINS
    
    # L: Lightness (0-255 in OpenCV)
    hist_l = cv2.calcHist([image], [0], None, [bins], [0, 256])
    # A: Green-Red axis (0-255 in OpenCV, centered at 128)
    hist_a = cv2.calcHist([image], [1], None, [bins], [0, 256])
    # B: Blue-Yellow axis (0-255 in OpenCV, centered at 128)
    hist_b = cv2.calcHist([image], [2], None, [bins], [0, 256])
    
    # Concatenate and flatten
    histogram = np.concatenate([hist_l.flatten(), hist_a.flatten(), hist_b.flatten()])
    
    # Normalize (L2 normalization)
    histogram = histogram / (np.linalg.norm(histogram) + 1e-8)
    
    return histogram.astype(np.float32)


# Backward compatibility
def get_color(image):
    """Legacy function - use get_color_histogram() instead."""
    return get_color_histogram(image)
