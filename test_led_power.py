"""Power helper must wait for confirmed LED cleanup."""
from types import SimpleNamespace
import unittest
from test_power_bridge import PowerBridgeTest as _PowerTests

class LedPowerTest(unittest.TestCase):
    setUpClass = _PowerTests.__dict__["setUpClass"]
    setUp = _PowerTests.setUp
    tearDown = _PowerTests.tearDown
    launch = _PowerTests.launch
    calls = _PowerTests.calls
    until = _PowerTests.until
    def test_led_cleanup_gates_standby(self):
        b=self.launch();self.playback.state='stopped'
        light=SimpleNamespace(quiescent=False,state='stopping',off=lambda:None)
        b._light=light;b.standby()
        self.assertTrue(b.busy);self.assertEqual(self.calls(),[])
        light.quiescent=True
        self.until(lambda:b.sleeping and not b.busy)
        self.assertEqual(self.calls(),['standby'])
    def test_failed_led_cleanup_blocks_shutdown(self):
        b=self.launch();self.playback.state='stopped'
        b._light=SimpleNamespace(quiescent=False,state='failed',off=lambda:None)
        b.poweroff();self.assertFalse(b.busy);self.assertEqual(self.calls(),[])
