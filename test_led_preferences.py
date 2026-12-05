import json
from pathlib import Path
import tempfile
import unittest
import led_preferences as prefs

class LedPreferencesTest(unittest.TestCase):
 def test_round_trip_and_missing_defaults(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'led-settings.json'
   self.assertEqual(prefs.read(p),prefs.DEFAULTS)
   value=dict(mode='music',brightness=.55,gain=12.,colour='#FF0080')
   prefs.write(p,value)
   self.assertEqual(prefs.read(p),dict(value,colour='#ff0080'))
   self.assertEqual(list(Path(d).iterdir()),[p])
 def test_corrupt_file_preserved(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'led-settings.json';p.write_text('{broken')
   with self.assertRaises(ValueError):prefs.read(p)
   self.assertEqual(p.read_text(),'{broken')
 def test_invalid_values_rejected(self):
  for key,value in [('mode','bad'),('brightness',True),('brightness',float('nan')),('gain',0),('gain',101),('colour','red')]:
   with self.subTest(key=key,value=value),self.assertRaises(ValueError):prefs.validate(dict(prefs.DEFAULTS,**{key:value}))
