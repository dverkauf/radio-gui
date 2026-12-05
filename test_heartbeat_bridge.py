import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtGui import QGuiApplication
from playback_bridge import PlaybackBridge

class HeartbeatBridgeTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.app=QGuiApplication.instance() or QGuiApplication([]);cls.app.setQuitOnLastWindowClosed(False)
 def test_delayed_gui_timer_logs_gap_and_still_sends_ping(self):
  with tempfile.TemporaryDirectory() as d:
   script=Path(d)/'peer.py';script.write_text('import sys\nfor line in sys.stdin:\n pass\n')
   bridge=PlaybackBridge(d,process_command=[sys.executable,str(script)])
   try:
    bridge._timer.stop();bridge._last_heartbeat_at=time.monotonic()-10
    capture=io.StringIO()
    with patch.object(bridge,'_send') as send,contextlib.redirect_stderr(capture):
     bridge._heartbeat();send.assert_called_once_with({'command':'ping'})
    self.assertIn('gui_gap_seconds=',capture.getvalue())
   finally:bridge.shutdown()
 def test_backend_timeout_details_reach_log_without_extra_fields(self):
  details=dict(age_seconds=16.2,wall_delta_seconds=0.1,received_commands=20,pid=123,loop_seconds=0.02,secret='DO_NOT_LOG')
  with tempfile.TemporaryDirectory() as d:
   script=Path(d)/'peer.py'
   message=dict(type='error',message='GUI heartbeat expired.',heartbeat=details)
   script.write_text('import sys\nprint('+repr(json.dumps(message))+',flush=True)\nfor line in sys.stdin:\n pass\n')
   capture=io.StringIO()
   with contextlib.redirect_stderr(capture):
    bridge=PlaybackBridge(d,process_command=[sys.executable,str(script)])
    try:
     deadline=time.monotonic()+4
     while bridge.error!='GUI heartbeat expired.' and time.monotonic()<deadline:
      self.app.processEvents();time.sleep(.01)
     self.assertEqual(bridge.error,'GUI heartbeat expired.')
    finally:bridge.shutdown()
   self.assertIn('backend_timeout=',capture.getvalue());self.assertNotIn('DO_NOT_LOG',capture.getvalue())
