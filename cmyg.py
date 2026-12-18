"""C-2 experimental JPEG-derived profile. XYZ D65 to Green, Magenta, Cyan, Yellow."""
import numpy as np

from capture import _plane, _smooth


# TIFF/EP color codes, starting at the full mosaic origin before DefaultCropOrigin.
PATTERN = bytes((5, 3, 1, 4))  # Yellow/Cyan, Green/Magenta
PLANES = bytes((1, 4, 3, 5))
SCALE = 1_000_000
MATRIX = (101445, 645583, -10641,
          912847, -101808, 17604,
          243927, 92551, 620486,
          747554, 462219, -217671)
NEUTRAL = (730417, 784993, 1000000, 935739)  # fixed Diag4 white estimate
RGB_TO_XYZ = np.array([[.4124564, .3575761, .1804375],
                       [.2126729, .7151522, .0721750],
                       [.0193339, .1191920, .9503041]])


def render(mosaic):
    """Linear RGB preview/fallback only. Nothing here changes the native samples."""
    xyz_to_camera = np.array(MATRIX).reshape(4, 3) / SCALE
    rgb_from_camera = np.linalg.pinv(xyz_to_camera @ RGB_TO_XYZ).astype(np.float32)
    planes = [_plane(mosaic, y, x) for y, x in ((1, 0), (1, 1), (0, 1), (0, 0))]
    luminance = sum(planes)
    smoothed = np.stack([_smooth(_smooth(p)) for p in planes], axis=-1)
    detail = luminance / np.maximum(smoothed.sum(axis=-1), 1e-6)
    return (smoothed @ rgb_from_camera.T) * (detail / 1023)[..., None]
