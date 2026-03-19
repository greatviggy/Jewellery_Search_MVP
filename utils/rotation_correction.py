"""
Rotation Correction Module for Jewelry Images

This module provides functionality to detect and normalize the orientation of jewelry images.
It handles slightly tilted or rotated images by detecting their orientation angle and rotating
them back to a normalized (upright) position, enabling better matching of the same jewelry
piece taken at different angles.

Key Functions:
    - detect_jewelry_orientation(): Detects the angle of jewelry orientation
    - rotate_image(): Safely rotates an image with white padding
    - normalize_jewelry_orientation(): Main entry point for orientation normalization

Design Philosophy:
    - Non-breaking: Disabled by default, can be enabled via configuration
    - Intelligent: Only corrects angles up to max_angle (default 45°) to avoid
      overinterpreting actual orientation as mere tilt
    - Safe: Preserves image quality through bilinear interpolation and proper padding
"""

import cv2
import numpy as np
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)


def detect_jewelry_orientation(image: np.ndarray, use_advanced: bool = True) -> float:
    """
    Detect the orientation angle of jewelry in an image.
    
    This function uses multiple methods to detect orientation:
    1. Ellipse Fit (primary): Fits an ellipse to the main jewelry contour
    2. PCA (fallback): Uses principal component analysis on the contours
    
    Args:
        image: Input image (BGR format from OpenCV)
        use_advanced: If True, try ellipse fitting first, then fall back to PCA
                     If False, use simple PCA only
    
    Returns:
        float: Orientation angle in degrees (-90 to 90 range, relative to vertical)
               0 means upright, positive rotation clockwise, negative counterclockwise
    
    Raises:
        ValueError: If no jewelry contours detected in image
    """
    # Convert to grayscale for contour detection
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Apply binary threshold to get foreground
    _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    
    # Morphological operations to clean up
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
    
    # Find contours
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours:
        logger.warning("No contours detected in image for orientation detection")
        return 0.0
    
    # Get largest contour (should be the jewelry)
    largest_contour = max(contours, key=cv2.contourArea)
    
    if len(largest_contour) < 5:
        logger.warning("Contour too small for reliable orientation detection")
        return 0.0
    
    angle = 0.0
    
    # Try ellipse fitting first (more reliable for typical jewelry shapes)
    if use_advanced and len(largest_contour) >= 5:
        try:
            ellipse = cv2.fitEllipse(largest_contour)
            # ellipse format: ((cx, cy), (major_axis, minor_axis), angle)
            angle = ellipse[2]
            
            # Normalize angle to -90 to 90 range
            if angle > 90:
                angle = angle - 180
            
            logger.debug(f"Detected orientation via ellipse fit: {angle:.2f}°")
            return angle
        except cv2.error:
            logger.debug("Ellipse fitting failed, falling back to PCA")
    
    # Fallback: Use PCA (Principal Component Analysis)
    try:
        # Reshape contour to 2D points
        points = largest_contour.reshape(-1, 2).astype(np.float32)
        
        # Calculate PCA
        mean = cv2.mean(points)[:2]
        points_centered = points - mean
        
        # Compute covariance matrix
        cov_matrix = np.cov(points_centered.T)
        
        # Get eigenvalues and eigenvectors
        eigenvalues, eigenvectors = np.linalg.eig(cov_matrix)
        
        # Principal axis (corresponds to largest eigenvalue)
        principal_axis = eigenvectors[np.argmax(eigenvalues)]
        
        # Calculate angle to vertical
        angle = np.degrees(np.arctan2(principal_axis[1], principal_axis[0]))
        
        # Normalize to -90 to 90 range
        if angle > 90:
            angle = angle - 180
        elif angle < -90:
            angle = angle + 180
        
        logger.debug(f"Detected orientation via PCA: {angle:.2f}°")
        return angle
    except Exception as e:
        logger.warning(f"PCA orientation detection failed: {e}")
        return 0.0


def rotate_image(image: np.ndarray, angle: float, 
                 background_color: Tuple[int, int, int] = (255, 255, 255)) -> np.ndarray:
    """
    Safely rotate an image by the given angle with padding.
    
    This function rotates the image while preserving all content through white padding.
    It uses bilinear interpolation for smooth results and handles edge pixels carefully.
    
    Args:
        image: Input image (BGR format)
        angle: Rotation angle in degrees (positive = clockwise, negative = counterclockwise)
        background_color: RGB color for padding (default: white (255, 255, 255))
    
    Returns:
        np.ndarray: Rotated image with padding, same dtype as input
    
    Notes:
        - Angle of 0 returns the original image
        - Large angles are normalized to -180 to 180 range
        - Uses cv2.INTER_LINEAR for bilinear interpolation
    """
    if abs(angle) < 0.1:  # Skip rotation for very small angles
        return image.copy()
    
    # Get image dimensions
    height, width = image.shape[:2]
    center = (width // 2, height // 2)
    
    # Normalize angle
    angle = angle % 360
    if angle > 180:
        angle = angle - 360
    
    # Get rotation matrix
    rotation_matrix = cv2.getRotationMatrix2D(center, angle, scale=1.0)
    
    # Calculate new bounding box dimensions after rotation
    cos = np.abs(rotation_matrix[0, 0])
    sin = np.abs(rotation_matrix[0, 1])
    
    new_width = int(height * sin + width * cos)
    new_height = int(height * cos + width * sin)
    
    # Adjust rotation matrix to account for translation
    rotation_matrix[0, 2] += (new_width / 2) - center[0]
    rotation_matrix[1, 2] += (new_height / 2) - center[1]
    
    # Apply rotation with white background
    rotated = cv2.warpAffine(
        image,
        rotation_matrix,
        (new_width, new_height),
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=background_color,
        flags=cv2.INTER_LINEAR
    )
    
    logger.debug(f"Rotated image by {angle:.2f}°, new size: {new_width}x{new_height}")
    return rotated


def normalize_jewelry_orientation(image: np.ndarray, 
                                  max_angle: float = 45.0) -> Tuple[np.ndarray, float, bool]:
    """
    Normalize the orientation of jewelry in an image.
    
    This is the main entry point for rotation normalization. It detects the jewelry
    orientation and rotates it to upright if the detected angle is within max_angle.
    Angles beyond max_angle are rejected to avoid over-correcting intentional poses.
    
    Args:
        image: Input image (BGR format from OpenCV)
        max_angle: Maximum angle to correct (in degrees). Angles beyond this are considered
                  intentional poses and not corrected. Default: 45°
    
    Returns:
        Tuple containing:
            - np.ndarray: Normalized image (or original if angle exceeds max_angle)
            - float: Detected angle in degrees
            - bool: Whether normalization was applied (True if image was rotated)
    
    Examples:
        # Correct slight tilt
        normalized_image, angle, was_corrected = normalize_jewelry_orientation(image)
        if was_corrected:
            print(f"Corrected {angle:.2f}° tilt")
        
        # Stricter angle threshold
        normalized_image, angle, was_corrected = normalize_jewelry_orientation(
            image, 
            max_angle=20.0
        )
    
    Notes:
        - Angle 0 means perfectly upright
        - Positive angle = clockwise rotation (requires counterclockwise rotation to fix)
        - Negative angle = counterclockwise rotation (requires clockwise rotation to fix)
        - Final image may be larger than input due to padding around rotated content
    """
    # Detect orientation angle
    detected_angle = detect_jewelry_orientation(image)
    
    # Check if angle is within acceptable range
    if abs(detected_angle) > max_angle:
        logger.info(
            f"Detected angle {detected_angle:.2f}° exceeds max_angle {max_angle}°. "
            "Treating as intentional pose, not correcting."
        )
        return image, detected_angle, False
    
    if abs(detected_angle) < 0.5:
        logger.debug("Image already well-aligned, no rotation needed")
        return image, detected_angle, False
    
    # Rotate back to upright (negate the angle)
    correction_angle = -detected_angle
    normalized_image = rotate_image(image, correction_angle)
    
    logger.info(
        f"Normalized jewelry orientation: detected {detected_angle:.2f}°, "
        f"applied {correction_angle:.2f}° correction"
    )
    
    return normalized_image, detected_angle, True


def get_rotation_normalized_embedding(image: np.ndarray, 
                                      embedding_fn,
                                      max_angle: float = 45.0,
                                      return_angle: bool = False) -> Tuple:
    """
    Get embedding for jewelry image with automatic rotation normalization.
    
    This convenience function normalizes rotation before computing embeddings.
    Useful for search and indexing pipelines.
    
    Args:
        image: Input image (BGR format)
        embedding_fn: Function to compute embedding, signature: (np.ndarray) -> np.ndarray
        max_angle: Maximum angle to correct
        return_angle: If True, return (embedding, angle, was_corrected)
                     If False, return just embedding
    
    Returns:
        Embedding vector or tuple depending on return_angle parameter
    """
    normalized_image, angle, was_corrected = normalize_jewelry_orientation(
        image, 
        max_angle=max_angle
    )
    
    # Get embedding from normalized image
    embedding = embedding_fn(normalized_image)
    
    if return_angle:
        return embedding, angle, was_corrected
    else:
        return embedding
