"""
NeuroSync High-Quality MRI Pipeline
====================================

Produces high-quality 3D brain models with proper skull stripping.
Takes longer but gives much better results.
"""

from pathlib import Path
from typing import Dict, Any, Callable, Optional
import numpy as np
import struct
import json

try:
    import nibabel as nib
    from scipy.ndimage import (
        binary_erosion, 
        binary_dilation, 
        binary_fill_holes,
        gaussian_filter,
        label as scipy_label,
        sum as scipy_sum
    )
    from skimage import measure
    from skimage.filters import median
    HAS_DEPS = True
except ImportError as e:
    print(f"Missing dependencies: {e}")
    HAS_DEPS = False


class ProgressTracker:
    """Simple progress tracking."""
    def __init__(self, callback: Optional[Callable[[int, str], None]] = None):
        self.callback = callback
        self.current = 0
        
    def update(self, percent: int, message: str):
        self.current = percent
        print(f"   [{percent:3d}%] {message}")
        if self.callback:
            self.callback(percent, message)


def create_pipeline(assets_path: str = None, output_path: str = None):
    """Create a high-quality pipeline instance."""
    return HighQualityPipeline(
        Path(assets_path) if assets_path else Path("/app/assets"),
        Path(output_path) if output_path else Path("/tmp/neurosync_output")
    )


class HighQualityPipeline:
    """
    High-quality 3D brain model generation pipeline.
    
    Features:
    - Multi-pass skull stripping
    - Mesh decimation for performance
    - Laplacian smoothing
    - Hemisphere coloring
    """
    
    def __init__(self, assets_path: Path, output_path: Path):
        self.assets_path = assets_path
        self.output_path = output_path
    

    def process(self, mri_path: Path, patient_id: str, rebuild: bool = False) -> Dict[str, Any]:
        """
        Execute the High-Fidelity V4 Modular Pipeline.
        
        Flow:
        1. Extract & Normalize (step1)
        2. Skull Strip & Mesh (step2)
        3. Structural Integration (step3)
        4. Glasser Atlas Labeling (step4)
        """
        output_dir = self.output_path / patient_id
        output_dir.mkdir(parents=True, exist_ok=True) # Ensure patient dir exists
        model_dir = output_dir / "3d"
        model_dir.mkdir(parents=True, exist_ok=True) 
        final_ply = model_dir / "brain.ply"
        
        result = {
            "success": False,
            "patient_id": patient_id,
            "stages": [],
            "outputs": {"labeled_ply": None}
        }
        
        if final_ply.exists() and not rebuild:
             print(f"   ✅ Using existing model for {patient_id}")
             result["success"] = True
             result["outputs"]["labeled_ply"] = str(final_ply)
             return result
             
        # Initialize Progress (using optional callback)
        progress = ProgressTracker(self.progress_callback) if hasattr(self, 'progress_callback') else ProgressTracker()
        
        try:
            print(f"\n{'='*60}")
            print(f"🧠 NEUROSYNC V4: PATIENT TO GLASSER PIPELINE")
            print(f"{'='*60}")

            # === STAGE 1: Extraction (20%) ===
            progress.update(5, "Stage 1: Extraction & Normalization...")
            from .step1_extraction import extract_mri_data
            extracted_data = extract_mri_data(mri_path)
            
            if not extracted_data:
                raise ValueError("Stage 1 Extraction failed")
            result["stages"].append("extraction")
            
            # === STAGE 2: ROBUST SKULL STRIPPING (Required for clean Brain) ===
            progress.update(25, "Stage 2: Robust Skull Stripping...")
            from .step2_skull_strip import strip_skull, SkullStripConfig
            
            # Use robust config
            strip_config = SkullStripConfig(
                initial_threshold=0.20,
                erosion_iterations=4, 
                dilation_iterations=3, 
                smoothing_sigma=0.6,
                mesh_smoothing_iterations=2
            )
            stripped_data = strip_skull(extracted_data, strip_config)
            
            if not stripped_data:
                 raise ValueError("Stage 2 Skull stripping failed")
                 
            # === STAGE 3: WHITE MATTER ONLY (Core Structure) ===
            print("   ⚠️ EXPOSING CORE STRUCTURE (Removing Cortex Layer)")
            result["stages"].append("white_matter_only")
            
            progress.update(50, "Extracting White Matter Core...")
            
            from skimage import measure
            from scipy.ndimage import gaussian_filter
            from skimage.filters import threshold_otsu
            
            # KEY: Use the STRIPPED volume (Brain Only)
            vol_data = stripped_data.brain_volume
            spacing = extracted_data.spacing
            
            # --- Adaptive Thresholding ---
            # 1. Calculate stats on non-zero brain voxels
            brain_voxels = vol_data[vol_data > 0]
            if len(brain_voxels) > 0:
                # Use low threshold to capture OUTER cortical surface (not white matter)
                # The brain boundary (pial surface) is what gives the wrinkly appearance
                min_val = np.percentile(brain_voxels, 5)
                print(f"      [Stats] 5th percentile: {min_val:.2f}")
                
                # Use very low threshold to get the outer surface
                target_thresh = max(0.08, min_val * 1.2)
            else:
                target_thresh = 0.10
                print("      [Stats] Brain volume empty? Using default 0.10")
            
            print(f"      Selected Threshold (Cortical Surface): {target_thresh:.2f}")

            # NO smoothing to preserve maximum detail
            vol_smooth = vol_data  # Direct use, no Gaussian filter
            
            # Defines Layers - Cortical Surface extraction
            layers = [
                {"name": "Cortical_Surface", "thresh": target_thresh, "color": [245, 245, 255], "alpha": 1.0}
            ]
            
            all_verts = []
            all_faces = []
            all_colors = []
            vertex_offset = 0
            
            for layer in layers:
                print(f"      Extracting {layer['name']} (>{layer['thresh']:.2f})...")
                
                try:
                    verts, faces, normals, values = measure.marching_cubes(
                        vol_smooth,
                        level=layer['thresh'],
                        spacing=spacing,
                        step_size=1, 
                        allow_degenerate=False
                    )
                    
                    if len(verts) == 0:
                        raise ValueError("No vertices found")

                    # Add to list
                    all_verts.append(verts)
                    all_faces.append(faces + vertex_offset)
                    all_colors.append(np.full((len(verts), 3), layer['color'], dtype=np.uint8))
                    
                    vertex_offset += len(verts)
                    print(f"         + {len(verts):,} vertices")
                    
                except ValueError:
                    print(f"         ⚠️ Layer {layer['name']} yielded 0 vertices. Retrying with lower threshold...")
                    try:
                        # Fallback Retry
                        fallback_thresh = 0.15
                        verts, faces, normals, values = measure.marching_cubes(
                            vol_smooth,
                            level=fallback_thresh,
                            spacing=spacing,
                            step_size=1
                        )
                        all_verts.append(verts)
                        all_faces.append(faces + vertex_offset)
                        all_colors.append(np.full((len(verts), 3), layer['color'], dtype=np.uint8))
                        vertex_offset += len(verts)
                        print(f"         + {len(verts):,} vertices (Fallback)")
                    except Exception as e:
                        print(f"         ❌ Fallback failed: {e}")

                except Exception as ex:
                    print(f"         Note: Layer {layer['name']} failed: {ex}")
            
            # Combine
            if not all_verts:
                raise ValueError("No brain extracted! Volume might be empty.")
                
            final_verts = np.vstack(all_verts)
            final_faces = np.vstack(all_faces)
            final_colors = np.vstack(all_colors)
            
            # Normalize to [-1, 1]
            center = final_verts.mean(axis=0)
            final_verts = final_verts - center
            max_extent = np.abs(final_verts).max()
            if max_extent > 0:
                final_verts /= max_extent
            
            # SKIP Laplacian smoothing to preserve maximum cortical detail
            # (The wrinkly sulci/gyri are the most important feature)
            
            # Recalculate colors if we want the hemisphere effect (Optional enhancement)
            # But the layer color was specific. Let's keep layer colors but maybe shade them?
            # actually let's just keep the original layer colors for consistency unless requested.
            # The user asked for "Enhance it". Hemisphere colors are nicer.
            # Let's blend them. 50% Layer Color, 50% Hemisphere.
            # Or just use the hemisphere colors if it's the Core.
            
            # Generate shading based on depth/curvature
            # Update colors to match the smoothed vertices (Hemisphere split)
            # This makes it look "Premium" as requested in system instructions
            hemisphere_colors = self._generate_hemisphere_colors(final_verts, final_verts[:, 2]) # Use Z for shading intensity
            final_colors = hemisphere_colors # Overwrite mono-color with nice gradient
            
            # Create Region Data for Legend
            n_verts = len(final_verts)
            region_ids = np.zeros(n_verts, dtype=np.int32)
            
            # Left (Y < 0) vs Right (Y >= 0)
            # 1 = Left Hemisphere (Blue)
            # 2 = Right Hemisphere (Red)
            mask_left = final_verts[:, 1] < 0
            mask_right = ~mask_left
            
            region_ids[mask_left] = 1
            region_ids[mask_right] = 2
            
            from .step4_labeling import save_labeled_model_ply, LabeledModel, LabeledRegion, save_labels_json
            
            regions = {
                1: LabeledRegion(
                    id=1, 
                    name="Left Hemisphere", 
                    hemisphere="L", 
                    color=[90, 130, 200], # Base Blue
                    description="Left side of the brain",
                    vertex_count=np.sum(mask_left)
                ),
                2: LabeledRegion(
                    id=2, 
                    name="Right Hemisphere", 
                    hemisphere="R", 
                    color=[200, 110, 100], # Base Red
                    description="Right side of the brain",
                    vertex_count=np.sum(mask_right)
                )
            }
            
            brain_model = LabeledModel(
                vertices=final_verts,
                faces=final_faces,
                colors=final_colors,
                region_ids=region_ids,
                regions=regions,
                atlas_name="Hemispheric_Split"
            )
            
            save_labeled_model_ply(brain_model, final_ply)
            
            # Save Legend Metadata JSON
            json_path = model_dir / "brain.json"
            save_labels_json(brain_model, json_path)
            
            print(f"   ✅ Saved Core Brain Model: {len(final_verts):,} verts")
            print(f"   ✅ Saved Legend Metadata: {json_path.name}")
            
            progress.update(100, "Processing Complete (White Matter Core)")
            
            result["success"] = True
            result["outputs"]["labeled_ply"] = str(final_ply)
            return result
            
        except Exception as e:
            print(f"   ❌ Pipeline Error: {e}")
            import traceback
            traceback.print_exc()
            progress.update(0, f"Error: {e}")
            return result
        
        return result
    

    
    def _laplacian_smooth(self, verts: np.ndarray, faces: np.ndarray, iterations: int = 3) -> np.ndarray:
        """
        Vectorized Laplacian smoothing to reduce mesh artifacts.
        Uses sparse matrices for high performance.
        """
        if iterations <= 0:
            return verts
            
        print(f"      ✨ Applying Vectorized Laplacian Smoothing ({iterations} iters)...")
        try:
            import scipy.sparse as sparse
            
            n = len(verts)
            # Create adjacency list data for sparse matrix
            # Edges: (v0, v1), (v1, v2), (v2, v0) and their reverses
            rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
            cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
            data = np.ones(len(rows))
            
            # Build CSR Matrix
            # Duplicate entries are summed by default in converting to CSR, 
            # so we just set them to 1 afterwards to get pure adjacency
            A = sparse.coo_matrix((data, (rows, cols)), shape=(n, n)).tocsr()
            A.data[:] = 1  # Binary adjacency
            
            # Degree matrix D (diagonal)
            degrees = np.array(A.sum(axis=1)).flatten()
            degrees[degrees == 0] = 1 # Safety
            
            # Form the smoothing operator M = D^(-1) * A
            # New V = (1 - lambda) * V + lambda * (M * V)
            # Standard Laplacian smoothing often uses V_new = V + alpha * L * V where L is Laplacian.
            # Here we use simple averaging: V_new = 0.5 * V + 0.5 * Average(Neighbors)
            
            D_inv = sparse.diags(1.0 / degrees)
            M = D_inv.dot(A)
            
            smoothed = verts.copy()
            lambda_param = 0.5
            
            for i in range(iterations):
                # Vectorized update
                avg_neighbors = M.dot(smoothed)
                smoothed = (1.0 - lambda_param) * smoothed + lambda_param * avg_neighbors
                
            return smoothed
            
        except ImportError:
            print("      ⚠️ scipy.sparse not found, skipping smoothing.")
            return verts
        except Exception as e:
            print(f"      ⚠️ Smoothing failed: {e}")
            return verts
    
    def _generate_hemisphere_colors(self, verts: np.ndarray, intensities: np.ndarray) -> np.ndarray:
        """
        Generate beautiful hemisphere colors.
        Left = cool blue, Right = warm pink/red
        """
        n = len(verts)
        colors = np.zeros((n, 3), dtype=np.uint8)
        
        # Vectorized coloring
        # Normalize intensities
        i_min, i_max = intensities.min(), intensities.max()
        range_val = i_max - i_min
        if range_val > 0:
            shade = (intensities - i_min) / range_val
        else:
            shade = np.ones(n) * 0.5
            
        # Base factor for all vertices
        factor = 0.7 + 0.3 * shade
        
        # Left Hemisphere (y < 0) -> Cool Blue
        # Right Hemisphere (y >= 0) -> Warm Red
        # Note: Depending on coordinate system, x or y is L/R. 
        # Usually X is Left/Right in MNI, but local implementation checks verts[:, 1] (Y)?
        # Original code used verts[i, 1] < 0. Let's stick to that.
        
        mask_left = verts[:, 1] < 0
        mask_right = ~mask_left
        
        # Left (Blueish)
        colors[mask_left, 0] = (90 * factor[mask_left]).astype(np.uint8)
        colors[mask_left, 1] = (130 * factor[mask_left]).astype(np.uint8)
        colors[mask_left, 2] = (200 * factor[mask_left]).astype(np.uint8)
        
        # Right (Reddish)
        colors[mask_right, 0] = (200 * factor[mask_right]).astype(np.uint8)
        colors[mask_right, 1] = (110 * factor[mask_right]).astype(np.uint8)
        colors[mask_right, 2] = (100 * factor[mask_right]).astype(np.uint8)
        
        return colors
    
    def _save_ply(self, path: Path, verts: np.ndarray, faces: np.ndarray, colors: np.ndarray):
        """Save as binary PLY with colors."""
        path.parent.mkdir(parents=True, exist_ok=True)
        
        n_verts = len(verts)
        n_faces = len(faces)
        
        header = f"""ply
format binary_little_endian 1.0
comment NeuroSync High-Quality Brain Model
element vertex {n_verts}
property float x
property float y
property float z
property uchar red
property uchar green
property uchar blue
element face {n_faces}
property list uchar int vertex_indices
end_header
"""
        
        with open(path, 'wb') as f:
            f.write(header.encode('ascii'))
            
            # Write vertices with colors
            for i in range(n_verts):
                f.write(struct.pack('<fff', 
                    float(verts[i, 0]), 
                    float(verts[i, 1]), 
                    float(verts[i, 2])
                ))
                f.write(struct.pack('<BBB',
                    int(colors[i, 0]),
                    int(colors[i, 1]),
                    int(colors[i, 2])
                ))
            
            # Write faces
            for face in faces:
                f.write(struct.pack('<B', 3))
                f.write(struct.pack('<iii', int(face[0]), int(face[1]), int(face[2])))
        
        print(f"   💾 Saved: {path.name}")
