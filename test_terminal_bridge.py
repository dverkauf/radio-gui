import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import time
import unittest
from PySide6.QtGui import QGuiApplication
from terminal_bridge import TerminalBridge

class TerminalBridgeTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.app=QGuiApplication.instance() or QGuiApplication([])
 def until(self,predicate):
  deadline=time.monotonic()+5
  while not predicate() and time.monotonic()<deadline:self.app.processEvents();time.sleep(.01)
  self.assertTrue(predicate())
 def test_disabled_does_not_spawn(self):
  bridge=TerminalBridge(enabled=False);bridge.open();self.assertFalse(bridge.running);self.assertIsNone(bridge.fd);bridge.shutdown()
 def test_command_and_shutdown_reap_shell(self):
  bridge=TerminalBridge();self.addCleanup(bridge.shutdown);bridge.open();pid=bridge.proc.pid
  self.until(lambda:'radio$ ' in bridge.output)
  bridge.submit("printf '\\u03b1\\u03b2\\u03b3\\n'");self.until(lambda:'αβγ' in bridge.output)
  bridge.shutdown();self.assertIsNone(bridge.fd);self.assertFalse(bridge.running)
  self.assertFalse(os.path.exists('/proc/'+str(pid)))
 def test_output_is_bounded(self):
  bridge=TerminalBridge();self.addCleanup(bridge.shutdown);bridge.open()
  bridge.submit("printf '%070000d\\n' 1");self.until(lambda:len(bridge.output)>=65536)
  self.assertLessEqual(len(bridge.output),65536)
