"""Resolve viewer capture and same-frame refresh in isolated helper processes."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time


def _resolve():
    if sys.platform == "darwin":
        root = Path("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting")
    elif os.name == "nt":
        root = Path(os.environ["PROGRAMDATA"]) / "Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting"
    else:
        root = Path("/opt/resolve/Developer/Scripting")
    sys.path.insert(0, str(root / "Modules"))
    import DaVinciResolveScript as api
    return api.scriptapp("Resolve")


def _export(path):
    resolve = _resolve()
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


def _refresh(resolve, project_id, timeline_id):
    """Request a redraw only while the original Color page is stationary."""
    if not resolve or resolve.GetCurrentPage() != "color":
        return False
    manager = resolve.GetProjectManager()
    project = manager.GetCurrentProject()
    if not project or project.GetUniqueId() != project_id or project.IsRenderingInProgress():
        return False
    timeline = project.GetCurrentTimeline()
    if not timeline or timeline.GetUniqueId() != timeline_id:
        return False
    position = timeline.GetCurrentTimecode()
    time.sleep(.08)
    current = manager.GetCurrentProject()
    if not current or current.GetUniqueId() != project_id or current.IsRenderingInProgress():
        return False
    active = current.GetCurrentTimeline()
    if (not active or active.GetUniqueId() != timeline_id or resolve.GetCurrentPage() != "color"
            or not position or active.GetCurrentTimecode() != position):
        return False
    return bool(active.SetCurrentTimecode(position))


def _watch(root):
    resolve = _resolve()
    project = resolve and resolve.GetProjectManager().GetCurrentProject()
    timeline = project and project.GetCurrentTimeline()
    if not timeline:
        return False
    ids = project.GetUniqueId(), timeline.GetUniqueId()
    if not all(ids):
        return False
    last = 0
    while root.is_dir() and not (root / "closed").exists():
        time.sleep(.1)
        try:
            seq = int((root / "ack").read_text())
            if seq <= last:
                continue
            rendered = root / "rendered"
            if rendered.exists() and int(rendered.read_text()) >= seq:
                last = seq
                continue
        except (OSError, ValueError):
            continue
        if _refresh(resolve, *ids):
            last = seq
        else:
            time.sleep(.5)
    return True


def watch_live(root):
    return subprocess.Popen([sys.executable, "-I", __file__, "--live", str(root)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--live":
        sys.exit(0 if _watch(Path(sys.argv[2])) else 1)
    sys.exit(0 if _export(sys.argv[1]) else 1)
