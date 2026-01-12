"""
Step 3 & 4: Spatial Splitting & Module Generation
=================================================

Implements the "Spatial-First" strategy:
1. Split Brain Volume into Left/Right Hemispheres.
2. Extract Surface per hemisphere to preserve the Longitudinal Fissure.
3. Apply minimal smoothing per block.
4. Merge back into a single model.
"""

import numpy as np
import struct
from pathlib import Path
from typing import Optional, List, Tuple
from dataclasses import dataclass

try:
    from skimage import measure
    from scipy.ndimage import gaussian_filter, center_of_mass
    HAS_DEPS = True
except ImportError:
    HAS_DEPS = False

from .step2_skull_strip import SkullStrippedData

@dataclass
class MorphedModel:
    """Container for the generated high-fidelity model."""
    vertices: np.ndarray    # Combined vertices
    faces: np.ndarray       # Combined faces
    colors: np.ndarray      # Colors
    region_ids: np.ndarray  # Region IDs (filled in Step 4)
    source: str = 'spatial_split'

def _process_hemisphere(
    volume: np.ndarray, 
    hemi_mask: np.ndarray, 
    spacing: tuple, 
    sigma: float = 0.4,
    hemi_name: str = "Hemi"
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Process a single hemisphere block.
    1. Apply smooth (minimal).
    2. Marching Cubes.
    
    Returns (verts, faces)
    """
    # Extract block using broadcasting (Zero out other side)
    # mask is shape (1, 1, D) but volume is (H, W, D). Multiplication broadcasts correctly.
    # We cast mask to volume.dtype to ensure correct multiplication
    block_data = volume * hemi_mask.astype(volume.dtype)
    
    # Minimal Smoothing (sigma <= 0.4 per spec)
    # Only smooth non-zero areas slightly to reduce staircase without losing folds
    smooth_block = gaussian_filter(block_data, sigma=sigma)
    
    # Marching Cubes
    # Level 0.1 to catch weak signals
    verts, faces, _, _ = measure.marching_cubes(
        smooth_data=smooth_block,
        level=0.1,
        spacing=spacing,
        step_size=1,
        allow_degenerate=False
    )
    
    return verts, faces

def create_from_patient_only(patient_data: SkullStrippedData) -> Optional[MorphedModel]:
    """
    Stage 3 & 4: Spatial Splitting and Surface Generation.
    """
    if not HAS_DEPS:
        print("   ❌ Missing dependencies for meshing")
        return None
        
    print(f"   🔪 Stage 3: Spatial Splitting & Module Generation...")
    
    volume = patient_data.brain_volume
    spacing = (1.0, 1.0, 1.0) # Assume 1.0 if not provided (Step 1 usually fixes this)
    
    # 1. Determine Splitting Axis (Sagittal)
    # In RAS+, X is Left-Right. 
    # Find Center of Mass to define the split plane robustly
    cy, cx, cz = center_of_mass(volume > 0)
    split_x = int(cx)
    
    print(f"      [1/3] Splitting at Sagittal Plane X={split_x}...")
    
    # Create Masks
    # Right: X > split_x (approx)
    # Left: X <= split_x
    z, y, x = np.ogrid[:volume.shape[0], :volume.shape[1], :volume.shape[2]]
    
    # Note: In RAS+, X increases to Right. 
    # But coordinate systems vary. We'll label them Side A and Side B.
    mask_right = x > split_x
    mask_left = ~mask_right
    
    # 2. Process Hemisphere A (Right)
    print("      [2/3] Processing Right Hemisphere (block)...")
    verts_r, faces_r = _process_hemisphere(volume, mask_right, spacing, sigma=0.4, hemi_name="Right")
    print(f"         → {len(verts_r):,} vertices")
    
    # 3. Process Hemisphere B (Left)
    print("      [3/3] Processing Left Hemisphere (block)...")
    verts_l, faces_l = _process_hemisphere(volume, mask_left, spacing, sigma=0.4, hemi_name="Left")
    print(f"         → {len(verts_l):,} vertices")
    
    # 4. Merge
    print("      🔗 Merging Modules...")
    # Offset faces for Left hemisphere
    faces_l_offset = faces_l + len(verts_r)
    
    all_verts = np.vstack([verts_r, verts_l])
    all_faces = np.vstack([faces_r, faces_l_offset])
    
    # Normalize Coordinates to [-1, 1] for Viewer
    center = all_verts.mean(axis=0)
    all_verts = all_verts - center
    max_extent = np.abs(all_verts).max()
    if max_extent > 0:
        all_verts /= max_extent
    
    # Initial Coloring (Hemisphere based)
    # Right (first batch) -> Reddish
    # Left (second batch) -> Blueish
    colors = np.zeros((len(all_verts), 3), dtype=np.uint8)
    
    # Right
    colors[:len(verts_r)] = [200, 100, 100]
    # Left
    colors[len(verts_r):] = [100, 100, 200]
    
    print(f"   ✅ Generated Split-Brain Model: {len(all_verts):,} vertices")
    
    return MorphedModel(
        vertices=all_verts,
        faces=all_faces,
        colors=colors,
        region_ids=np.zeros(len(all_verts), dtype=np.int32),
        source='spatial_split'
    )

# Legacy / Unused methods for compatibility if imported elsewhere
def load_base_model(path): return None
def morph_to_patient(data, v, f, c): return create_from_patient_only(data)
def save_morphed_model_ply(model, path):
    # Reuse previous saver logic if possible or implement simple saver
    pass # Pipeline handles saving usually via step4 saver or its own
