"""One-shot still from the active Resolve viewer, only on explicit request."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def _export(path):
    if sys.platform == "darwin":
        root = Path("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting")
    elif os.name == "nt":
        root = Path(os.environ["PROGRAMDATA"]) / "Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting"
    else:
        root = Path("/opt/resolve/Developer/Scripting")
    sys.path.insert(0, str(root / "Modules"))
    import DaVinciResolveScript as api
    resolve = api.scriptapp("Resolve")
    project = resolve and resolve.GetProjectManager().GetCurrentProject()
    return bool(project and project.GetCurrentTimeline() and
                project.ExportCurrentFrameAsStill(str(path)))


def capture():
    """Keep the scripting library and its lifetime out of the editor process."""
    from . import png
    import numpy as np
    with tempfile.TemporaryDirectory(prefix="filmlab-viewer-") as folder:
        path = Path(folder) / "viewer.png"
        try:
            subprocess.run([sys.executable, "-I", __file__, str(path)], timeout=15,
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            frame = png.read(path)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise ValueError("Open a timeline in Resolve Studio with local scripting enabled, "
                             "or use Open still.") from exc
    if frame.ndim != 3 or frame.shape[2] < 3:
        raise ValueError("Resolve returned an unsupported still. Try Open still.")
    stride = max(1, int(np.ceil(max(frame.shape[:2]) / 480)))
    return np.ascontiguousarray(frame[::stride, ::stride, :3])


if __name__ == "__main__":
    sys.exit(0 if _export(sys.argv[1]) else 1)
