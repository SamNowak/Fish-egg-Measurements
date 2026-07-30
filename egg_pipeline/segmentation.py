"""Segmentation: grayscale image -> labelled egg objects.

One public entry point, ``segment()``, dispatches on ``cfg.seg_method`` so the method
is swappable. The default ``"otsu"`` does:
    Otsu threshold (dark foreground) -> morphological cleanup -> fill holes ->
    border removal -> size filter -> conditional watershed to split touching eggs.

A clean seam is left for a learned segmenter (e.g. Cellpose-SAM): implement
``_segment_cellpose`` and add the branch in ``segment()``. Nothing downstream changes
because every method returns the same ``SegResult`` (an integer label image).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi
from skimage import filters, morphology, measure, segmentation
from skimage.feature import peak_local_max

from .config import Config, DEFAULT


@dataclass
class SegResult:
    labels: np.ndarray            # int label image (0 = background), eggs relabelled 1..N
    n_eggs: int
    n_removed_border: int = 0
    n_removed_size: int = 0
    n_removed_shape: int = 0
    n_split_watershed: int = 0
    notes: list = field(default_factory=list)


def _mm2_to_px(area_mm2: float, um_per_px: float) -> float:
    px_area_um2 = um_per_px ** 2
    return area_mm2 * 1e6 / px_area_um2     # mm^2 -> um^2 -> px


def segment(gray: np.ndarray, um_per_px: float, cfg: Config = DEFAULT) -> SegResult:
    """Dispatch to the configured segmentation method."""
    if cfg.seg_method == "otsu":
        return _segment_otsu(gray, um_per_px, cfg)
    if cfg.seg_method == "cellpose":
        # --- SEAM for Cellpose-SAM -------------------------------------------
        # Implement _segment_cellpose(gray, um_per_px, cfg) returning a SegResult
        # with the same label-image contract, then this branch wires it in.
        raise NotImplementedError("Cellpose-SAM segmentation not yet implemented")
    raise ValueError(f"unknown seg_method: {cfg.seg_method!r}")


def _segment_otsu(gray: np.ndarray, um_per_px: float, cfg: Config) -> SegResult:
    notes: list = []
    min_area = _mm2_to_px(cfg.min_egg_area_mm2, um_per_px)
    max_area = _mm2_to_px(cfg.max_egg_area_mm2, um_per_px)

    # 1) Threshold. Eggs are darker than background.
    t = filters.threshold_otsu(gray)
    mask = gray < t if cfg.foreground_is_dark else gray > t

    # 2) Morphological cleanup.
    if cfg.morph_open_radius > 0:
        mask = morphology.opening(mask, morphology.disk(cfg.morph_open_radius))
    if cfg.morph_close_radius > 0:
        mask = morphology.closing(mask, morphology.disk(cfg.morph_close_radius))

    # 3) Fill holes (eggs have bright specular centres).
    if cfg.fill_holes:
        mask = ndi.binary_fill_holes(mask)

    # 4) Remove objects touching the image border (partial eggs).
    labels = measure.label(mask)
    n_removed_border = 0
    if cfg.exclude_border:
        before = labels.max()
        labels = segmentation.clear_border(labels)
        n_removed_border = before - len(np.unique(labels)[1:])

    # 5) Size filter (drops debris and obviously-merged mega-blobs). NO solidity
    #    check here: a merged two-egg blob can have low solidity but should be SPLIT
    #    by watershed, not dropped.
    labels, n_removed_size, _ = _filter_objects(labels, min_area, max_area, 0.0)

    # 6) Conditional watershed: only split components much larger than a typical egg.
    n_split = 0
    if cfg.watershed_enabled:
        labels, n_split = _conditional_watershed(labels, min_area, max_area, cfg)

    # 7) Final size + shape filter. Solidity now drops debris-tailed blobs that
    #    watershed could not split (a thin tail makes no distance-transform peak).
    labels, extra_size, n_removed_shape = _filter_objects(
        labels, min_area, max_area, cfg.min_egg_solidity)
    n_removed_size += extra_size

    labels = measure.label(labels > 0)   # compact, contiguous labels 1..N
    n_eggs = int(labels.max())
    return SegResult(
        labels=labels, n_eggs=n_eggs,
        n_removed_border=int(n_removed_border),
        n_removed_size=int(n_removed_size),
        n_removed_shape=int(n_removed_shape),
        n_split_watershed=int(n_split), notes=notes,
    )


def _filter_objects(labels: np.ndarray, min_area: float, max_area: float,
                    min_solidity: float):
    """Keep objects within [min_area, max_area] AND solidity >= min_solidity.

    Returns (relabelled image, n_removed_for_size, n_removed_for_shape).
    """
    out = np.zeros_like(labels)
    n_size = n_shape = 0
    next_lbl = 1
    for p in measure.regionprops(labels):
        if not (min_area <= p.area <= max_area):
            n_size += 1
            continue
        if min_solidity > 0.0 and p.solidity < min_solidity:
            n_shape += 1
            continue
        out[labels == p.label] = next_lbl
        next_lbl += 1
    return out, n_size, n_shape


def _conditional_watershed(labels, min_area, max_area, cfg: Config):
    """Split only connected components substantially larger than a typical egg.

    Single, well-separated eggs (the common case here) are left untouched.
    """
    props = measure.regionprops(labels)
    if not props:
        return labels, 0
    areas = np.array([p.area for p in props])
    median_egg = float(np.median(areas))
    split_threshold = cfg.watershed_split_area_factor * median_egg

    out = np.zeros_like(labels)
    next_lbl = 1
    n_split = 0
    for p in props:
        comp = labels == p.label
        if p.area <= split_threshold:
            out[comp] = next_lbl
            next_lbl += 1
            continue
        # Candidate merged blob -> try to split via distance-transform watershed.
        dist = ndi.distance_transform_edt(comp)
        coords = peak_local_max(
            dist, min_distance=cfg.watershed_min_distance_px,
            labels=comp, exclude_border=False,
        )
        if len(coords) < 2:
            out[comp] = next_lbl
            next_lbl += 1
            continue
        markers = np.zeros(dist.shape, dtype=int)
        for i, (r, c) in enumerate(coords, start=1):
            markers[r, c] = i
        ws = segmentation.watershed(-dist, markers, mask=comp)
        pieces = [lab for lab in np.unique(ws)[1:]
                  if min_area <= (ws == lab).sum() <= max_area]
        if len(pieces) >= 2:
            for lab in pieces:
                out[ws == lab] = next_lbl
                next_lbl += 1
            n_split += 1
        else:
            out[comp] = next_lbl
            next_lbl += 1
    return out, n_split
