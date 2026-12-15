def find_object(rgb):
    """Largest strongly saturated blob right of the robot parts. The camera is fixed at home, so the
    orange/yellow robot hardware always sits in the left 30 % of the frame and is gated out by position.
    (The table mask from table_mask() is unreliable here: the lid's reflection splits it.)"""
    hsv = np.asarray(Image.fromarray(rgb).convert("HSV")).astype(np.int32)
    h, w = hsv.shape[:2]
    obj = (hsv[..., 1] > 170) & (hsv[..., 2] > 100)   # saturated and bright; drops the pale green tag
    obj[:, : int(0.30 * w)] = False
    lab, sizes = label(obj)
    if len(sizes) < 2 or max(sizes[1:]) < 0.002 * h * w:   # < 0.2 % of the frame: nothing real
        return None, None
    k = int(np.argmax(sizes[1:])) + 1
    return None, lab == k


# ASSUMED camera pose for arm coordinates (not measured). Hand at the sim home pose, pointing down; camera at the
# assumed D435i mount; image up = base +x, image right = base -y; flat surface CAM_HEIGHT below the camera (rivet
# estimate). Object height is ignored, so positions and sizes are those of its outline projected onto that surface.
CAM_XYZ = (0.2261 + 0.07, 0.0, 0.5193 - 0.02)  # base frame, metres
CAM_HEIGHT = 0.29
MAX_JAW = 0.080
