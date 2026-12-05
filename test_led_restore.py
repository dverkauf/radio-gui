from pathlib import Path
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from led_bridge import LedBridge
from test_internet_bridge import BridgeTest as _Fixture
import led_preferences as prefs

class LedRestoreTest(unittest.TestCase):
 setUpClass=classmethod(_Fixture.setUpClass.__func__)
 def test_saved_mode_restores_and_standby_keeps_preferences(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'led-settings.json'
   prefs.write(p,dict(mode='steady',brightness=.4,gain=12.,colour='#ff0000'))
   worker=Path(d)/'worker.py'
   worker.write_text("import json,sys\nprint(json.dumps({'type':'ready','mode':sys.argv[sys.argv.index('--mode')+1]}),flush=True)\nsys.stdin.read()\nprint(json.dumps({'type':'off'}),flush=True)\n")
   b=LedBridge(settings_path=p,process_command=[sys.executable,str(worker)])
   def until(predicate):
    end=time.monotonic()+4
    while not predicate() and time.monotonic()<end:self.app.processEvents();time.sleep(.005)
    self.assertTrue(predicate(),b.message)
   try:
    until(lambda:b.state=='running')
    self.assertEqual(b.mode,'steady');self.assertEqual(b.brightness,.4)
    b.suspend();until(lambda:b.quiescent)
    self.assertEqual(prefs.read(p)['mode'],'steady')
    b.off();self.assertEqual(prefs.read(p)['mode'],'off')
   finally:b.shutdown()
 def test_offscreen_does_not_read_or_write_saved_settings(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'led-settings.json';p.write_text('broken')
   b=LedBridge(enabled=False,settings_path=p)
   try:
    b.apply('steady',.4,6.,'#ff0000');b.off()
    self.assertEqual(p.read_text(),'broken');self.assertTrue(b.quiescent)
   finally:b.shutdown()
