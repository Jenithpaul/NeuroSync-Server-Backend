"""
Step 4: Glasser Atlas Labeling
==============================

Labels brain regions according to the Glasser HCP-MMP1.0 Atlas.
Each region gets a unique key and color.
"""

import json
import numpy as np
from pathlib import Path
from typing import Dict, Optional, List, Any
from dataclasses import dataclass

from .step3_morphing import MorphedModel


@dataclass
class LabeledRegion:
    """A labeled brain region."""
    id: int
    name: str
    hemisphere: str  # 'L' or 'R'
    color: List[int]  # RGB
    description: str
    vertex_count: int


@dataclass
class LabeledModel:
    """Model with Glasser Atlas labels."""
    vertices: np.ndarray
    faces: np.ndarray
    colors: np.ndarray
    region_ids: np.ndarray
    regions: Dict[int, LabeledRegion]
    atlas_name: str = "Glasser HCP-MMP1.0"


def load_glasser_lookup(lookup_path: Path) -> Dict[str, Any]:
    """Load Glasser Atlas lookup table."""
    if not lookup_path.exists():
        print(f"   ⚠️ Glasser lookup not found: {lookup_path}")
        return _create_default_lookup()
    
    try:
        with open(lookup_path, 'r') as f:
            data = json.load(f)
        print(f"   ✅ Loaded Glasser lookup: {len(data.get('regions', {}))} regions")
        return data
    except Exception as e:
        print(f"   ❌ Failed to load lookup: {e}")
        return _create_default_lookup()


def _create_default_lookup() -> Dict[str, Any]:
    """Create a default region lookup if Glasser atlas unavailable."""
    return {
        "format": "neuronotion_glasser_lookup",
        "version": "1.0",
        "num_regions": 10,
        "regions": {
            "0": {"name": "Background", "color": [50, 50, 50], "description": "Unlabeled"},
            "1": {"name": "V1", "color": [255, 0, 0], "description": "Primary Visual Cortex"},
            "2": {"name": "V2", "color": [240, 20, 20], "description": "Secondary Visual Cortex"},
            "8": {"name": "M1", "color": [0, 0, 255], "description": "Primary Motor Cortex"},
            "24": {"name": "A1", "color": [0, 255, 0], "description": "Primary Auditory Cortex"},
            "51": {"name": "S1", "color": [255, 255, 0], "description": "Primary Somatosensory"},
            "74": {"name": "44", "color": [255, 0, 255], "description": "Broca's Area (Pars Opercularis)"},
            "75": {"name": "45", "color": [240, 20, 240], "description": "Broca's Area (Pars Triangularis)"},
            "85": {"name": "FEF", "color": [0, 255, 255], "description": "Frontal Eye Field"},
            "100": {"name": "PFC", "color": [255, 128, 0], "description": "Prefrontal Cortex"},
        }
    }


def label_brain_regions(
    model: MorphedModel,
    lookup_data: Dict[str, Any]
) -> LabeledModel:
    """
    Step 4: Apply Glasser Atlas labels to brain model.
    
    Uses spatial heuristics to assign region IDs based on vertex position.
    In production, this would use proper atlas registration.
    
    Args:
        model: Morphed model from Step 3
        lookup_data: Glasser lookup dictionary
        
    Returns:
        LabeledModel with region IDs and colors
    """
    print(f"   🏷️ Applying Glasser Atlas labels...")
    
    vertices = model.vertices
    regions_lookup = lookup_data.get("regions", {})
    
    n_verts = len(vertices)
    region_ids = np.zeros(n_verts, dtype=np.int32)
    colors = np.zeros((n_verts, 3), dtype=np.uint8)
    
    # Calculate bounding box for normalization
    v_min = vertices.min(axis=0)
    v_max = vertices.max(axis=0)
    v_range = v_max - v_min
    v_range[v_range == 0] = 1  # Avoid division by zero
    
    # Normalize vertices to 0-1 range
    normalized = (vertices - v_min) / v_range
    
    # Assign regions based on spatial location
    # This is a heuristic - real atlas registration would be more accurate
    region_counts = {}
    
    for i in range(n_verts):
        nx, ny, nz = normalized[i]
        x, y, z = vertices[i]
        
        # Determine hemisphere
        is_right = x > 0
        hemisphere_offset = 0 if is_right else 180
        
        # Assign region based on position (simplified heuristic)
        if nz > 0.7:  # Superior (top)
            if ny > 0.6:  # Anterior-superior
                region_id = 8 + hemisphere_offset  # Motor
            else:  # Posterior-superior
                region_id = 1 + hemisphere_offset  # Visual
        elif nz < 0.3:  # Inferior (bottom)
            if ny > 0.5:
                region_id = 24 + hemisphere_offset  # Auditory/Temporal
            else:
                region_id = 100 + hemisphere_offset  # Occipital
        else:  # Middle
            if ny > 0.7:  # Frontal
                region_id = 74 + hemisphere_offset  # Broca's/Frontal
            elif ny < 0.3:  # Occipital
                region_id = 1 + hemisphere_offset  # Visual
            else:  # Parietal
                region_id = 51 + hemisphere_offset  # Somatosensory
        
        region_ids[i] = region_id
        region_counts[region_id] = region_counts.get(region_id, 0) + 1
        
        # Get color from lookup
        region_key = str(region_id % 180)  # Base region (without hemisphere offset)
        if region_key in regions_lookup:
            colors[i] = regions_lookup[region_key].get("color", [128, 128, 128])
        else:
            # Default hemisphere coloring
            if is_right:
                colors[i] = [200, 160, 160]
            else:
                colors[i] = [160, 160, 200]
    
    # Build regions dictionary
    regions = {}
    for rid, count in region_counts.items():
        base_id = rid % 180
        hemisphere = 'R' if rid < 180 else 'L'
        region_key = str(base_id)
        
        if region_key in regions_lookup:
            region_info = regions_lookup[region_key]
            regions[rid] = LabeledRegion(
                id=rid,
                name=f"{hemisphere}_{region_info.get('name', f'Region{base_id}')}",
                hemisphere=hemisphere,
                color=region_info.get('color', [128, 128, 128]),
                description=region_info.get('description', ''),
                vertex_count=count
            )
        else:
            regions[rid] = LabeledRegion(
                id=rid,
                name=f"{hemisphere}_Unknown_{base_id}",
                hemisphere=hemisphere,
                color=[128, 128, 128],
                description="",
                vertex_count=count
            )
    
    print(f"   ✅ Labeled {len(regions)} regions across {n_verts:,} vertices")
    
    return LabeledModel(
        vertices=vertices,
        faces=model.faces,
        colors=colors,
        region_ids=region_ids,
        regions=regions
    )


def save_labels_json(labeled: LabeledModel, output_path: Path) -> bool:
    """
    Save region labels as JSON with unique keys.
    
    Format:
    {
        "atlas": "Glasser HCP-MMP1.0",
        "total_vertices": 12345,
        "total_regions": 42,
        "regions": {
            "1": {"name": "R_V1", "hemisphere": "R", "color": [255,0,0], ...},
            "181": {"name": "L_V1", "hemisphere": "L", "color": [255,0,0], ...},
            ...
        },
        "vertex_labels": [1, 1, 2, 2, 8, 8, ...] // region ID per vertex
    }
    """
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Build JSON structure
        regions_dict = {}
        for rid, region in labeled.regions.items():
            regions_dict[str(rid)] = {
                "name": region.name,
                "hemisphere": region.hemisphere,
                "color": region.color,
                "description": region.description,
                "vertex_count": region.vertex_count
            }
        
        data = {
            "atlas": labeled.atlas_name,
            "total_vertices": len(labeled.vertices),
            "total_regions": len(labeled.regions),
            "regions": regions_dict,
            # Don't include full vertex_labels for large models (too big)
            "vertex_labels_sample": labeled.region_ids[:1000].tolist()
        }
        
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"   💾 Saved labels: {output_path.name}")
        return True
        
    except Exception as e:
        print(f"   ❌ Save failed: {e}")
        return False


def save_labeled_model_ply(labeled: LabeledModel, output_path: Path) -> bool:
    """Save labeled model as PLY with colors."""
    import struct
    
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        n_verts = len(labeled.vertices)
        n_faces = len(labeled.faces) if labeled.faces is not None and len(labeled.faces) > 0 else 0
        
        header = f"""ply
format binary_little_endian 1.0
comment Generated by NeuroSync Pipeline Step 4 - Glasser Atlas
comment Atlas: {labeled.atlas_name}
comment Regions: {len(labeled.regions)}
element vertex {n_verts}
property float x
property float y
property float z
property uchar red
property uchar green
property uchar blue
property int region_id
"""
        if n_faces > 0:
            header += f"""element face {n_faces}
property list uchar int vertex_indices
"""
        header += "end_header\n"
        
        with open(output_path, 'wb') as f:
            f.write(header.encode('ascii'))
            
            for i in range(n_verts):
                f.write(struct.pack('<fff',
                    float(labeled.vertices[i, 0]),
                    float(labeled.vertices[i, 1]),
                    float(labeled.vertices[i, 2])
                ))
                f.write(struct.pack('<BBB',
                    int(labeled.colors[i, 0]),
                    int(labeled.colors[i, 1]),
                    int(labeled.colors[i, 2])
                ))
                f.write(struct.pack('<i', int(labeled.region_ids[i])))
            
            if n_faces > 0:
                for face in labeled.faces:
                    f.write(struct.pack('<B', 3))
                    f.write(struct.pack('<iii',
                        int(face[0]), int(face[1]), int(face[2])
                    ))
        
        print(f"   💾 Saved labeled PLY: {output_path.name}")
        return True
        
    except Exception as e:
        print(f"   ❌ Save failed: {e}")
        return False
