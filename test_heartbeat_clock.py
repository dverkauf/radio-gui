"""Deterministic real-PHP watchdog tests: no sleep, network, audio or saved data."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

@unittest.skipUnless(shutil.which('php'), 'PHP required')
class HeartbeatClockTest(unittest.TestCase):
 def run_clock(self, statements):
  path=str(Path(__file__).with_name('backend')/'GuiHeartbeat.php')
  code='require '+json.dumps(path)+''';
$t=100.0; $w=1000.0;
$h=new GuiHeartbeat(static function() use (&$t): float {return $t;}, static function() use (&$w): float {return $w;});
'''+statements
  result=subprocess.run(['php','-r',code],text=True,capture_output=True,timeout=5)
  self.assertEqual(result.returncode,0,result.stderr)
  return json.loads(result.stdout)
 def test_forward_wall_jump_does_not_expire(self):
  self.assertFalse(self.run_clock('$w+=86400; $t+=2; echo json_encode($h->expired());'))
 def test_backward_wall_jump_cannot_prevent_expiry(self):
  self.assertTrue(self.run_clock('$w-=86400; $t+=16; echo json_encode($h->expired());'))
 def test_exact_boundary_and_contact_reset(self):
  self.assertEqual(self.run_clock('$t+=15; $a=$h->expired(); $t+=0.1; $b=$h->expired(); $h->contact(); echo json_encode([$a,$b,$h->expired()]);'),[False,True,False])
 def test_diagnostics_record_elapsed_time_clock_drift_and_count(self):
  d=self.run_clock('$h->contact(); $t+=16; $w+=76; echo json_encode($h->diagnostics());')
  self.assertEqual(d['age_seconds'],16);self.assertEqual(d['wall_delta_seconds'],60)
  self.assertEqual(d['received_commands'],1);self.assertGreater(d['pid'],0)
