from pathlib import Path
import tempfile
import unittest
from display_mode import detect
from remote_desktop import command

class DisplayModeTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.drm=self.root/'drm';self.inputs=self.root/'input'
  self.connector('card0-DSI-2','connected');self.connector('card2-HDMI-A-1','disconnected');self.connector('card2-Writeback-1','unknown')
  event=self.inputs/'event6/device';(event/'capabilities').mkdir(parents=True)
  (event/'properties').write_text('2');(event/'capabilities/abs').write_text('3')
 def connector(self,name,status):
  path=self.drm/name;path.mkdir(parents=True,exist_ok=True);(path/'status').write_text(status)
 def test_touchscreen_only_selects_its_card(self):
  self.assertEqual(detect(self.drm,self.inputs),{'device':'/dev/dri/card0','connector':'card0-DSI-2'})
 def test_external_display_uses_desktop(self):
  self.connector('card2-HDMI-A-1','connected');self.assertIsNone(detect(self.drm,self.inputs))
 def test_unknown_physical_connector_uses_desktop(self):
  self.connector('card2-HDMI-A-1','unknown');self.assertIsNone(detect(self.drm,self.inputs))
 def test_no_touch_input_uses_desktop(self):
  (self.inputs/'event6/device/properties').write_text('0');self.assertIsNone(detect(self.drm,self.inputs))
 def test_no_display_uses_desktop(self):
  self.connector('card0-DSI-2','disconnected');self.assertIsNone(detect(self.drm,self.inputs))
 def test_multiple_dsi_panels_use_desktop(self):
  self.connector('card1-DSI-1','connected');self.assertIsNone(detect(self.drm,self.inputs))
 def test_vnc_separate_display_direct_access_and_resolution(self):
  args=command(Path('/example'),Path('/secret/passwd'))
  self.assertEqual(args[1],':2');self.assertEqual(args[args.index('-localhost')+1],'no')
  self.assertEqual(args[args.index('-geometry')+1],'1680x1050')
  self.assertNotIn('wayvnc',args);self.assertNotIn('sudo',args)
