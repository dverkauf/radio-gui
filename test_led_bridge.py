"""Qt ownership tests using fake workers only."""
from pathlib import Path
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from PySide6.QtCore import QProcess
from led_bridge import LedBridge
from test_internet_bridge import BridgeTest

class LedBridgeTest(unittest.TestCase):
    setUpClass=classmethod(BridgeTest.setUpClass.__func__)
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.bridge=None
    def tearDown(self):
        if self.bridge:
            self.bridge.shutdown()
            self.assertEqual(self.bridge._process.state(),QProcess.NotRunning)
        self.tmp.cleanup()
    def launch(self,body=None):
        p=self.root/'worker.py'
        p.write_text(body or '''import json,sys,time
from pathlib import Path
mode=sys.argv[sys.argv.index('--mode')+1]
path=Path(__file__).with_name('events')
with path.open('a') as f:f.write('start '+mode+'\\n')
print(json.dumps({'type':'ready','mode':mode}),flush=True)
sys.stdin.read()
time.sleep(.04)
with path.open('a') as f:f.write('off '+mode+'\\n')
print(json.dumps({'type':'off'}),flush=True)
''')
        self.bridge=LedBridge(process_command=[sys.executable,str(p)]);return self.bridge
    def until(self,predicate):
        end=time.monotonic()+4
        while not predicate() and time.monotonic()<end:self.app.processEvents();time.sleep(.005)
        self.assertTrue(predicate(),self.bridge.message)
    def test_latest_mode_waits_for_confirmed_cleanup(self):
        b=self.launch();b.apply('music',.35,6,'#00ff80');self.until(lambda:b.state=='running')
        b.apply('steady',.2,6,'#ff0000');b.apply('music',.5,12,'#0000ff')
        self.until(lambda:b.state=='running' and b.brightness==.5)
        b.off();self.until(lambda:b.quiescent)
        self.assertEqual((self.root/'events').read_text().splitlines(),['start music','off music','start music','off music'])
    def test_off_cancels_queued_start(self):
        b=self.launch();b.apply('music',.35,6,'#00ff80');b.off()
        self.app.processEvents();self.assertTrue(b.quiescent)
        self.assertFalse((self.root/'events').exists())
    def test_crash_without_off_is_not_quiescent(self):
        b=self.launch('raise SystemExit(1)\n');b.apply('steady',.35,6,'#00ff80')
        self.until(lambda:b.state=='failed');self.assertFalse(b.quiescent)
    def test_offscreen_never_starts_hardware(self):
        self.bridge=LedBridge(enabled=False);b=self.bridge;b.apply('music',.35,6,'#00ff80')
        self.app.processEvents();self.assertTrue(b.quiescent);self.assertEqual(b.state,'off')
    def test_power_transition_blocks_new_start(self):
        b=self.launch();b.setPowerBridge(SimpleNamespace(busy=True,sleeping=False))
        b.apply('music',.35,6,'#00ff80');self.app.processEvents();self.assertTrue(b.quiescent)
    def test_shutdown_reaps_owned_worker(self):
        b=self.launch();b.apply('steady',.35,6,'#00ff80');self.until(lambda:b.state=='running')
        b.shutdown();self.assertTrue(b.quiescent)
