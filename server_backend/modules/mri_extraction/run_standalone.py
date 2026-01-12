
import sys
import os
from pathlib import Path

# Add project root to path
current_dir = Path(__file__).resolve().parent
server_backend_path = current_dir.parent.parent
sys.path.append(str(server_backend_path))

try:
    from modules.mri_extraction.pipeline import HighQualityPipeline as ExtractMRIPipeline
except ImportError:
    # Try adding one more level up if running from root
    sys.path.append(str(server_backend_path.parent))
    from server_backend.modules.mri_extraction.pipeline import HighQualityPipeline as ExtractMRIPipeline

def main():
    print("🚀 Starting Standalone MRI Extraction...")
    
    # 1. Define Input File (Relative to script for Docker compatibility)
    input_file = current_dir / "input.nii.gz"
    
    if not input_file.exists():
        print(f"❌ Input file not found: {input_file}")
        print("   Please ensure 'input.nii.gz' is in the mri_extraction folder.")
        return

    # 2. Output File
    output_base_dir = current_dir / "outputs"
    output_base_dir.mkdir(exist_ok=True)
    
    print(f"   📂 Input: {input_file}")
    print(f"   💾 Output Dir: {output_base_dir}")
    
    # 3. Initialize Pipeline
    # Assets Path (In Docker, it is /app/assets, mapped from ../assets)
    # Our script is in /app/modules/mri_extraction
    # Assets is /app/assets
    assets_path = Path("/app/assets")
    
    # Pipeline expects an output root path. It will create {output_root}/{patient_id} inside it.
    pipeline = ExtractMRIPipeline(assets_path, output_base_dir)
    
    # 4. Run Process
    patient_id = "standalone_test"
    try:
        # process(self, mri_path: Path, patient_id: str, rebuild: bool = False)
        result = pipeline.process(input_file, patient_id=patient_id, rebuild=True)
        
        if result["success"]:
            # The pipeline saves to: output_base_dir / patient_id / "3d" / "brain.ply"
            # The result["outputs"]["labeled_ply"] contains the absolute path.
            saved_path = Path(result["outputs"]["labeled_ply"])
            
            print(f"   ✅ Success! Pipeline finished.")
            print(f"   📍 Saved by pipeline at: {saved_path}")
            
            # Destination for easy access
            final_output_ply = output_base_dir / "final_output.ply"
            
            # Copy to local output
            import shutil
            if saved_path.exists():
                shutil.copy(saved_path, final_output_ply)
                print(f"   📦 Copied to: {final_output_ply}")
            else:
                 print(f"   ⚠️ Expected output file not found at {saved_path}")

        else:
            print("   ❌ Processing failed (Unknown error in result dictionary)")
            
    except Exception as e:
        print(f"   ❌ Execution Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
