"""
One-time patch for ChromaDB 0.4.22 compatibility with NumPy 2.0.
Run this once after setting up the conda environment.
Usage: python scripts/fix_chromadb.py
"""

import site
import os

def patch_chromadb():
    # Find the file across all site-packages paths
    for site_path in site.getsitepackages():
        target = os.path.join(site_path, "chromadb", "api", "types.py")
        if not os.path.exists(target):
            continue

        with open(target, "r") as f:
            content = f.read()

        if "np.float_" not in content:
            print("✅ ChromaDB already patched, nothing to do.")
            return

        patched = content.replace(
            "ImageDType = Union[np.uint, np.int_, np.float_]",
            "ImageDType = Union[np.uint, np.int_, np.float64]  # Patched for NumPy 2.0"
        )

        with open(target, "w") as f:
            f.write(patched)

        print(f"✅ Patched ChromaDB at: {target}")
        return

    print("❌ ChromaDB types.py not found. Is the conda environment active?")

if __name__ == "__main__":
    patch_chromadb()