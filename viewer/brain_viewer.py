"""Step 5b: Brain Atlas 3D viewer.

Explore one brain scan in 3D: a see-through brain, coloured tumour regions,
a slicing plane through the MRI, click-to-measure, and an agreement view that
shows where the model matched the experts.

Run from the project folder (with .venv active), after predict_case.py:
    python viewer/brain_viewer.py BRATS_001

Controls (also shown in the window):
    mouse drag   rotate        scroll   zoom
    p            model prediction
    g            ground truth (the experts' drawing)
    a            agreement: green = match, red = false alarm, blue = missed
    slider       brain transparency
    plane        drag the plane to slice through the MRI
    click        click a tumour region to see its volume
    o            record a 360-degree turntable GIF into outputs/

Educational project. Not for medical use.
"""
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
import pyvista as pv
from scipy import ndimage

DATA = Path("data/raw/Task01_BrainTumour")
PRED = Path("outputs/predictions")
OUT = Path("outputs")

# label number -> (name, colour). Colours match the explore notebook.
REGIONS = {
    1: ("Edema (swelling)", "gold"),
    2: ("Non-enhancing tumour", "red"),
    3: ("Enhancing tumour", "cyan"),
}
AGREEMENT = {
    "match": ("Model and experts agree", "limegreen"),
    "false_alarm": ("False alarm (model only)", "red"),
    "missed": ("Missed (experts only)", "royalblue"),
}


# ---------------------------------------------------------------- loading
def load_case(case):
    """Read the scan, the experts' labels and the model's prediction."""
    image = nib.load(DATA / "imagesTr" / f"{case}.nii.gz")
    flair = image.get_fdata(dtype=np.float32)[..., 0]          # channel 0 = FLAIR
    truth = np.asarray(nib.load(DATA / "labelsTr" / f"{case}.nii.gz").dataobj).astype(np.uint8)
    pred_path = PRED / f"{case}_pred.nii.gz"
    if not pred_path.exists():
        sys.exit(f"No prediction found. Run first: python scripts/predict_case.py {case}")
    pred = np.asarray(nib.load(pred_path).dataobj).astype(np.uint8)
    spacing = tuple(float(s) for s in image.header.get_zooms()[:3])   # mm per voxel

    # Cut away the empty air around the head (same box for all three volumes),
    # so the 3D scene is centred on the brain.
    xs, ys, zs = np.nonzero(flair > 0)
    box = tuple(slice(max(int(v.min()) - 4, 0), int(v.max()) + 5) for v in (xs, ys, zs))
    return flair[box], truth[box], pred[box], spacing, scores(pred, truth)


# ---------------------------------------------------------------- 3D shapes
def to_grid(volume, spacing):
    """Wrap a 3D numpy array as a PyVista grid (a 3D image with real-world spacing)."""
    grid = pv.ImageData(dimensions=volume.shape, spacing=spacing)
    grid.point_data["values"] = volume.flatten(order="F")   # VTK stores x fastest ("F" order)
    return grid


def mask_to_mesh(mask, spacing, smooth=True):
    """Turn a yes/no voxel mask into a smooth 3D surface (marching cubes)."""
    if not mask.any():
        return None
    # A little blur makes the surface less blocky before we trace it
    soft = ndimage.gaussian_filter(mask.astype(np.float32), sigma=1.0) if smooth else mask.astype(np.float32)
    mesh = to_grid(soft, spacing).contour([0.5], scalars="values")   # surface where value = 0.5
    if mesh.n_points == 0:
        return None
    return mesh.smooth(n_iter=30) if smooth else mesh


def volume_ml(mask, spacing):
    """Volume = number of voxels x size of one voxel (mm³), in millilitres."""
    return float(mask.sum() * np.prod(spacing) / 1000)


def dice(a, b):
    total = a.sum() + b.sum()
    return 1.0 if total == 0 else float(2 * (a & b).sum() / total)


def scores(pred, truth):
    """Dice for the 3 regions doctors use, on the full (uncropped) scan."""
    return {
        "WT": dice(pred > 0, truth > 0),
        "TC": dice(np.isin(pred, [2, 3]), np.isin(truth, [2, 3])),
        "ET": dice(pred == 3, truth == 3),
    }


# ---------------------------------------------------------------- the viewer
class BrainViewer:
    def __init__(self, case, off_screen=False):
        self.case = case
        flair, self.truth, self.pred, self.spacing, self.scores = load_case(case)
        self.plotter = pv.Plotter(off_screen=off_screen, window_size=(1280, 860))
        self.plotter.set_background("black", top="midnightblue")   # cinematic gradient
        self.groups = {}     # mode name -> list of actors
        self.info = {}       # actor -> text shown when clicked

        # 1. The brain: a soft, see-through shell around everything that isn't air
        brain_mask = ndimage.binary_fill_holes(flair > 0)
        brain = mask_to_mesh(brain_mask, self.spacing)
        self.brain_actor = self.plotter.add_mesh(brain, color="mistyrose", opacity=0.12,
                                                 smooth_shading=True, pickable=False)

        # 2. Tumour regions for prediction and ground truth
        self.groups["prediction"] = self._add_regions(self.pred, "Model")
        self.groups["truth"] = self._add_regions(self.truth, "Experts")

        # 3. Agreement view for the whole tumour
        p, t = self.pred > 0, self.truth > 0
        parts = {"match": p & t, "false_alarm": p & ~t, "missed": ~p & t}
        self.groups["agreement"] = []
        for key, mask in parts.items():
            name, colour = AGREEMENT[key]
            mesh = mask_to_mesh(mask, self.spacing)
            if mesh is not None:
                actor = self.plotter.add_mesh(mesh, color=colour, smooth_shading=True)
                self.info[actor] = f"{name}: {volume_ml(mask, self.spacing):.1f} mL"
                self.groups["agreement"].append(actor)

        # 4. A slicing plane through the MRI (drag the arrow or the plane)
        self.plotter.add_mesh_slice(to_grid(flair, self.spacing), normal="z", cmap="gray",
                                    show_scalar_bar=False, pickable=False,
                                    normal_rotation=True, outline_translation=False)

        # 5. Controls
        self.plotter.add_slider_widget(self._set_brain_opacity, rng=[0.0, 1.0], value=0.12,
                                       title="Brain opacity", pointa=(0.72, 0.08),
                                       pointb=(0.95, 0.08), style="modern")
        self.plotter.enable_mesh_picking(self._on_pick, show=False, left_clicking=True,
                                         use_actor=True, show_message=False)
        self.plotter.add_key_event("p", lambda: self.show("prediction"))
        self.plotter.add_key_event("g", lambda: self.show("truth"))
        self.plotter.add_key_event("a", lambda: self.show("agreement"))
        self.plotter.add_key_event("o", self.record_turntable)

        self.plotter.add_text(
            "p prediction   g ground truth   a agreement   click = volume   o = 360 GIF\n"
            "Educational project. Not for medical use.",
            position="lower_left", font_size=9, color="lightgray")
        self.plotter.camera_position = "yz"
        self.plotter.camera.azimuth = 35
        self.plotter.camera.elevation = 20
        self.plotter.reset_camera()
        self.plotter.camera.zoom(1.3)
        self.show("prediction")

    def _add_regions(self, labels, who):
        actors = []
        for value, (name, colour) in REGIONS.items():
            mask = labels == value
            mesh = mask_to_mesh(mask, self.spacing)
            if mesh is None:
                continue
            opacity = 0.35 if value == 1 else 1.0    # swelling see-through, core solid
            actor = self.plotter.add_mesh(mesh, color=colour, opacity=opacity, smooth_shading=True)
            self.info[actor] = f"{who}: {name}, {volume_ml(mask, self.spacing):.1f} mL"
            actors.append(actor)
        return actors

    # ---- callbacks
    def show(self, mode):
        """Show one group of shapes (prediction, truth or agreement) and hide the others."""
        for name, actors in self.groups.items():
            for actor in actors:
                actor.SetVisibility(name == mode)
        titles = {"prediction": "Model prediction", "truth": "Ground truth (experts)",
                  "agreement": "Agreement: green match, red false alarm, blue missed"}
        dice_text = "   ".join(f"{k} Dice {v:.2f}" for k, v in self.scores.items())
        self.plotter.add_text(f"Brain Atlas  |  {self.case}  |  {titles[mode]}\n{dice_text}",
                              position="upper_left", font_size=11, color="white", name="title")
        self.plotter.add_text("", position="upper_right", name="picked")
        self.plotter.render()

    def _set_brain_opacity(self, value):
        self.brain_actor.GetProperty().SetOpacity(value)

    def _on_pick(self, actor):
        text = self.info.get(actor, "")
        self.plotter.add_text(text, position="upper_right", font_size=12, color="yellow", name="picked")

    def record_turntable(self, frames=72):
        """Spin the camera once around the brain and save it as a GIF."""
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"turntable_{self.case}.gif"
        self.plotter.open_gif(str(path))
        for _ in range(frames):
            self.plotter.camera.azimuth += 360 / frames
            self.plotter.write_frame()
        self.plotter.mwriter.close()
        print("Saved", path)


if __name__ == "__main__":
    case = sys.argv[1] if len(sys.argv) > 1 else "BRATS_001"
    BrainViewer(case).plotter.show()
