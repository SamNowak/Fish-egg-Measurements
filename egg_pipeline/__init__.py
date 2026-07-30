"""Automated fish-egg diameter measurement from CZI microscopy images.

Modules:
    config        - all tunable parameters (single source of truth)
    logging_setup - timestamped run logger
    filename      - parse FishID / sample number from CZI filenames
    reader        - CZI -> 2-D grayscale array + microns/pixel (no source mutation)
    segmentation  - grayscale -> labelled eggs (swappable method behind one interface)
    measurement   - labels -> per-egg diameters in mm (multiple definitions)
    outputs       - Excel sheet, annotated overlays, per-image summary
    validation    - join to manual datasheet, error metrics, accuracy gate
"""
__version__ = "0.1.0"
