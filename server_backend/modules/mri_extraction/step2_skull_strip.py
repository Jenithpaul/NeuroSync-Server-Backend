"""
Step 2: Skull Stripping Module
==============================

Proper brain extraction using morphological operations.
Based on neuronotion-viewer logic.
"""

import numpy as np
from pathlib import Path
from typing import Optional, Tuple
from dataclasses import dataclass

try:
    from scipy.ndimage import (
        binary_erosion, 
        binary_dilation, 
        binary_fill_holes,
        binary_opening,
        gaussian_filter,
        label as scipy_label,
        sum as scipy_sum
    )
    from skimage import measure
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False
    print("Warning: scipy/skimage not available")

from .step1_extraction import ExtractedMRIData


@dataclass
class SkullStrippedData:
    """Container for skull-stripped data."""
    brain_mask: np.ndarray
    brain_volume: np.ndarray
    vertices: np.ndarray
    faces: np.ndarray
    intensities: np.ndarray
    skull_removed_pct: float


@dataclass 
class SkullStripConfig:
    """Configuration for skull stripping."""
    initial_threshold: float = 0.15       # Initial brain mask threshold
    erosion_iterations: int = 2           # Erode to disconnect skull
    dilation_iterations: int = 3          # Dilate back to recover brain
    surface_threshold: float = 0.15       # Marching cubes threshold
    smoothing_sigma: float = 1.5          # Gaussian smoothing
    keep_largest_component: bool = True
    mesh_smoothing_iterations: int = 0    # Optional Laplacian smoothing


def strip_skull(
    mri_data: ExtractedMRIData,
    config: Optional[SkullStripConfig] = None
) -> Optional[SkullStrippedData]:
    """
    Stage 2: Advanced Skull Stripping & Surface Extraction.
    
    Logic:
    1. Geometric Cropping (remove face/ears)
    2. Adaptive Otsu Thresholding
    3. Morphological Disconnection
    4. Largest Component Selection
    5. Marching Cubes Surface Extraction
    """
    if not HAS_SCIPY:
        print("   ⚠️ scipy not available - Falling back")
        return _fallback_strip(mri_data)
    
    config = config or SkullStripConfig()
    data = mri_data.volume
    spacing = mri_data.spacing
    
    print(f"   🧠 Stage 2: Robust Skull Stripping (Aggressive Hybrid)...")
    
    try:
        from scipy.ndimage import binary_erosion, binary_dilation, binary_fill_holes, binary_opening, gaussian_filter, label, center_of_mass
        
        # 1. Normalize (Safe clamp)
        data = np.clip(data, 0, 1)
        
        # === ADVANCED MULTI-PASS SKULL STRIPPING ===
        # Pass 1: Pre-processing (Anisotropic-like Smoothing)
        print("      [1/5] Smoothing (Sigma=1.0)...", flush=True)
        # Higher sigma removes marrow noise
        smooth = gaussian_filter(data, sigma=1.0)
        
        # Pass 2: Rough Brain Extraction (Otsu + Geometry)
        print("      [2/5] Rough Extraction (Otsu)...", flush=True)
        # Calculate Otsu on the NON-ZERO pixels only (ignore background)
        valid_pixels = smooth[smooth > 0.05]
        if len(valid_pixels) > 0:
            from skimage.filters import threshold_otsu
            thresh = threshold_otsu(valid_pixels)
        else:
            thresh = 0.15
            
        # Balanced threshold to include gray matter while excluding darker tissue
        rough_mask = smooth > (thresh * 0.90) 
        
        # Face/Neck Crop (Geometric - Robust CoM)
        # Find rough center using thresholded data
        mz, my, mx = center_of_mass(rough_mask)
        print(f"      [Smart Crop] CoM at: z={int(mz)}, y={int(my)}, x={int(mx)}")
        
        z, y, x = np.ogrid[:data.shape[0], :data.shape[1], :data.shape[2]]
        
        # Calculate dynamic radius based on rough mask bounding box to fit head
        bbox = np.where(rough_mask)
        if len(bbox[0]) > 0:
            rad_z = (np.max(bbox[0]) - np.min(bbox[0])) / 2.0
            rad_y = (np.max(bbox[1]) - np.min(bbox[1])) / 2.0
            rad_x = (np.max(bbox[2]) - np.min(bbox[2])) / 2.0
            # Ellipsoid factors: We want to be tighter on X (ears) and Y (face) than Z
            rad_base = np.mean([rad_y, rad_x]) 
        else:
            rad_base = min(data.shape) * 0.4
        
        # Distance from CoM
        dist_sq = ((x - mx)**2 + (y - my)**2 + (z - mz)**2)
        
        # Balanced crop (1.4x radius)
        geo_mask_loose = dist_sq < (rad_base * 1.4)**2
        rough_mask = rough_mask & geo_mask_loose
        
        # Pass 3: Morphological Peeling (BALANCED MODE)
        print("      [3/5] Morphological Peeling (BALANCED)...", flush=True)
        
        # Light noise removal
        mask = binary_opening(rough_mask, iterations=2)
        
        # Keep largest component (Head)
        labeled, _ = label(mask)
        if labeled.max() > 0:
            sizes = np.bincount(labeled.ravel())
            sizes[0] = 0
            mask = (labeled == np.argmax(sizes))

        # Iterative Peeling to remove skull connections
        # Moderate erosion to detach brain from skull
        eroded = binary_erosion(mask, iterations=6)
        
        # Keep LARGEST Component of the eroded mask (this should be just the brain)
        labeled, _ = label(eroded)
        if labeled.max() > 0:
            sizes = np.bincount(labeled.ravel())
            sizes[0] = 0
            largest_label = np.argmax(sizes)
            core_brain = (labeled == largest_label)
            
            # Distance check
            local_com = center_of_mass(core_brain)
            dist_to_main = np.sqrt((local_com[0]-mz)**2 + (local_com[1]-my)**2 + (local_com[2]-mx)**2)
            
            if dist_to_main > (rad_base * 0.5):
                print(f"      ⚠️ Warning: Largest component is far from center ({dist_to_main:.1f})")
                
        else:
            core_brain = eroded # Fallback

        # Pass 4: Conditional Dilation (Recover Cortex)
        print("      [4/5] Conditional Regrowth (Balanced)...", flush=True)
        
        # Calculate mean intensity of the Core Brain
        brain_mean = data[core_brain].mean()
        brain_std = data[core_brain].std()
        # Allow regrowth into similar-intensity tissue (1.0 std dev)
        upper_limit = brain_mean + 1.0 * brain_std 
        
        current_mask = core_brain
        # Dilate 5 times (slightly less than erosion to net-remove outer layers)
        for i in range(5):
            # Dilate by 1 step
            dilated = binary_dilation(current_mask, iterations=1)
            
            # The "New" pixels are Dilated - Current
            new_pixels = dilated & ~current_mask
            
            # Check intensity of new pixels
            # Keep only if intensity < upper_limit (not bone) AND > 0.05 (not air)
            valid_new = new_pixels & (data < upper_limit) & (data > 0.05)
            
            # Update mask
            current_mask = current_mask | valid_new
            
        mask = current_mask
        
        # Pass 5: Final Cleanup
        print("      [5/5] Final Polish...", flush=True)
        mask = binary_fill_holes(mask)
        mask = binary_opening(mask, iterations=1) # Smooth surface
        
        # Neck Cut (Bottom 15% - Increased safety)
        # Also limit top/sides using the CoM distance again?
        z_cut = int(mask.shape[0] * 0.15)
        mask[:z_cut, :, :] = 0
            
        # Apply mask
        brain_volume = data * mask
        
        # Smooth volume before meshing (light smoothing to preserve sulci)
        print("      🔬 Extracting Surface Mesh (sigma=0.3)...")
        smooth_data = gaussian_filter(brain_volume, sigma=0.3)
        
        verts, faces, normals, values = measure.marching_cubes(
            smooth_data,
            level=0.15,
            spacing=spacing,
            step_size=1,
            allow_degenerate=False
        )
        
        # Normalize Mesh to [-1, 1] range for Viewer consistency (Extraction Only Phase)
        # Usually Step 3/4 does this, but since we stop here, we normally output raw coords?
        # Step 4 saver expects raw coords usually, viewer handles scaling?
        # Actually Pipeline usually handles centering.
        # But wait, `step3` normalized it.
        # If I save RAW verts here, the viewer might look weird if it expects centered -1..1.
        # The viewer: "handleViewModeChange" scales things.
        # I should probably center it here if "Extraction Only" is the final output.
        # But let's trust the saver to save what we give it.
        # Step 4 saver saves AS IS.
        # I'll center/normalize it here to be safe and look good in Viewer.
        
        center = verts.mean(axis=0)
        verts = verts - center
        max_extent = np.abs(verts).max()
        if max_extent > 0:
            verts /= max_extent
            

        
        # Normalize Mesh to [-1, 1] range
        center = verts.mean(axis=0)
        verts = verts - center
        max_extent = np.abs(verts).max()
        if max_extent > 0:
            verts /= max_extent
            
        print(f"   ✅ Extracted: {len(verts):,} vertices")
        
        return SkullStrippedData(
            brain_mask=mask,
            brain_volume=brain_volume,
            vertices=verts,
            faces=faces,
            intensities=np.zeros(len(verts)), # Placeholder, filled by labeling step
            skull_removed_pct=100.0
        )
        
    except Exception as e:
        print(f"   ❌ Skull Stripping Failed: {e}")
        import traceback
        traceback.print_exc()
        return None


def _laplacian_smooth(vertices: np.ndarray, faces: np.ndarray, iterations: int = 3) -> np.ndarray:
    """
    Vectorized Laplacian smoothing to reduce mesh artifacts.
    Uses sparse matrices for high performance.
    """
    if iterations <= 0:
        return vertices
        
    try:
        import scipy.sparse as sparse
        
        n = len(vertices)
        # Create adjacency list data for sparse matrix
        rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
        cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
        data = np.ones(len(rows))
        
        # Build CSR Matrix
        A = sparse.coo_matrix((data, (rows, cols)), shape=(n, n)).tocsr()
        A.data[:] = 1  # Binary adjacency
        
        # Degree matrix D (diagonal)
        degrees = np.array(A.sum(axis=1)).flatten()
        degrees[degrees == 0] = 1 # Safety
        
        # Form the smoothing operator M = D^(-1) * A
        D_inv = sparse.diags(1.0 / degrees)
        M = D_inv.dot(A)
        
        smoothed = vertices.copy()
        lambda_param = 0.5
        
        for i in range(iterations):
            avg_neighbors = M.dot(smoothed)
            smoothed = (1.0 - lambda_param) * smoothed + lambda_param * avg_neighbors
            
        return smoothed
        
    except ImportError:
        return vertices
    except Exception as e:
        print(f"      ⚠️ Smoothing failed: {e}")
        return vertices


def _fallback_strip(mri_data: ExtractedMRIData) -> Optional[SkullStrippedData]:
    """Fallback when scipy unavailable."""
    print("   ⚠️ Using fallback (no skull stripping)")
    volume = mri_data.volume
    mask = volume > 0.2
    
    z, y, x = np.where(mask)
    vertices = np.column_stack((x, y, z)).astype(np.float32)
    
    if len(vertices) > 100000:
        idx = np.random.choice(len(vertices), 100000, replace=False)
        vertices = vertices[idx]
    
    return SkullStrippedData(
        brain_mask=mask,
        brain_volume=volume * mask,
        vertices=vertices,
        faces=np.array([], dtype=np.int32),
        intensities=np.ones(len(vertices), dtype=np.float32),
        skull_removed_pct=0.0
    )
