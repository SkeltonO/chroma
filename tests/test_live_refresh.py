import unittest
from unittest.mock import Mock, patch

from filmlab.resolve_frame import _refresh


class LiveRefreshTests(unittest.TestCase):
    def setUp(self):
        self.resolve = Mock()
        self.resolve.GetCurrentPage.return_value = "color"
        self.project = self.resolve.GetProjectManager.return_value.GetCurrentProject.return_value
        self.project.GetUniqueId.return_value = "project"
        self.project.IsRenderingInProgress.return_value = False
        self.timeline = self.project.GetCurrentTimeline.return_value
        self.timeline.GetUniqueId.return_value = "original"
        self.timeline.GetCurrentTimecode.return_value = "01:02:03:04"
        self.timeline.SetCurrentTimecode.return_value = True
        timer = patch("filmlab.resolve_frame.time.sleep")
        timer.start()
        self.addCleanup(timer.stop)

    def refresh(self):
        return _refresh(self.resolve, "project", "original")

    def test_stationary_frame_only(self):
        self.assertTrue(self.refresh())
        self.timeline.SetCurrentTimecode.assert_called_once_with("01:02:03:04")

    def test_playback(self):
        self.timeline.GetCurrentTimecode.side_effect = ["01:02:03:04", "01:02:03:06"]
        self.assertFalse(self.refresh())
        self.timeline.SetCurrentTimecode.assert_not_called()

    def test_changed_timeline(self):
        self.timeline.GetUniqueId.side_effect = ["original", "another"]
        self.assertFalse(self.refresh())
        self.timeline.SetCurrentTimecode.assert_not_called()

    def test_export_or_page_change(self):
        self.project.IsRenderingInProgress.return_value = True
        self.assertFalse(self.refresh())
        self.project.IsRenderingInProgress.return_value = False
        self.resolve.GetCurrentPage.side_effect = ["color", "edit"]
        self.assertFalse(self.refresh())
        self.timeline.SetCurrentTimecode.assert_not_called()

    def test_changed_project(self):
        self.project.GetUniqueId.return_value = "other"
        self.assertFalse(self.refresh())
        self.timeline.SetCurrentTimecode.assert_not_called()
