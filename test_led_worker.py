"""Worker lifetime tests with fake GPIO; no physical pins or audio are opened."""
import contextlib
import io
import json
import os
import signal
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import ModuleType
import led_worker

class LedWorkerTest(unittest.TestCase):
    def test_colour_validation(self):
        self.assertEqual(led_worker.colour('#ff0080'),(1,0,128/255))
        for value in ('red','#fff','#zz0000',None):
            with self.assertRaises(ValueError):led_worker.colour(value)

    def run_worker(self,fail=False):
        for sig in (signal.SIGINT, signal.SIGTERM):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        calls=[]
        class LED:
            def __init__(self,**kw):
                calls.append(kw)
                self.assert_common=kw['active_high'] is False
                if not self.assert_common:raise AssertionError('Common anode required')
            def off(self):calls.append('off')
            def close(self):calls.append('close')
        class Factory:
            def close(self):calls.append('factory-close')
        gpio=ModuleType('gpiozero');gpio.RGBLED=LED
        pins=ModuleType('gpiozero.pins');lgpio=ModuleType('gpiozero.pins.lgpio');lgpio.LGPIOFactory=Factory
        output=io.StringIO()
        with tempfile.TemporaryDirectory() as root, open(os.devnull) as stdin:
            with patch.dict(sys.modules,{'gpiozero':gpio,'gpiozero.pins':pins,'gpiozero.pins.lgpio':lgpio}), patch.dict(os.environ,{'XDG_RUNTIME_DIR':root}), patch.object(sys,'argv',['led_worker.py','--managed','--mode','steady']), patch.object(sys,'stdin',stdin), contextlib.redirect_stdout(output):
                if fail:
                    with patch.object(led_worker.select,'select',side_effect=RuntimeError('test failure')):
                        with self.assertRaises(RuntimeError):led_worker.main()
                else:led_worker.main()
        self.assertEqual(calls[-3:],['off','close','factory-close'])
        events=[json.loads(line)['type'] for line in output.getvalue().splitlines()]
        self.assertEqual(events,['ready','off'])
        self.assertEqual(calls[0]['red'],17)
        self.assertEqual(calls[0]['green'],27)
        self.assertEqual(calls[0]['blue'],22)
    def test_managed_eof_switches_off_and_releases_gpio(self):self.run_worker()
    def test_failure_switches_off_and_releases_gpio(self):self.run_worker(True)
