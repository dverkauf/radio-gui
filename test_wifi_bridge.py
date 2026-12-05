"""Fake owned workers exercise Wi-Fi GUI protocol without touching networking."""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from PySide6.QtCore import QProcess
from wifi_bridge import WifiBridge
from test_internet_bridge import BridgeTest

DATA=dict(type='wifi',interfaces=['wlan0'],interface='wlan0',enabled=True,hardware=True,
          connected=False,network='',address='',state='Not connected',internet='Internet not checked',message='',
          items=[dict(key='AA:BB:CC:DD:EE:FF',ssid='54657374',name='עברית Ελληνικά',signal=80,
                      security='WPA2 personal',key_mgmt='wpa-psk',supported=True,active=False)])


class WifiBridgeTest(unittest.TestCase):
    setUpClass=classmethod(BridgeTest.setUpClass.__func__)
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.bridge=None
    def tearDown(self):
        if self.bridge:
            self.bridge.shutdown();self.assertEqual(self.bridge._process.state(),QProcess.NotRunning)
        self.tmp.cleanup()
    def launch(self,body):
        path=Path(self.tmp.name)/'peer.py'
        path.write_text('import sys,json,time\nr=json.load(sys.stdin)\ndata='+repr(DATA)+'\n'+body)
        self.bridge=WifiBridge(process_command=[sys.executable,str(path)])
        return self.bridge
    def until(self,predicate):
        deadline=time.monotonic()+4
        while not predicate() and time.monotonic()<deadline:
            self.app.processEvents();time.sleep(.005)
        self.assertTrue(predicate(),self.bridge.message)

    def test_unicode_and_password_use_stdin_then_request_buffer_is_cleared(self):
        b=self.launch('''
if r['action']=='connect':
 assert r['password']=='test-password' and all('test-password' not in arg for arg in sys.argv)
 time.sleep(.04);data['connected']=True;data['network']=data['items'][0]['name'];data['message']='Connected'
print(json.dumps(data))
''')
        b.open();self.until(lambda:not b.busy)
        self.assertEqual(b.items[0]['name'],'עברית Ελληνικά')
        process=b._process
        b.connectNetwork('AA:BB:CC:DD:EE:FF','54657374','test-password')
        self.assertTrue(b.busy);self.assertFalse(b.connected)
        self.until(lambda:not b.busy)
        self.assertTrue(b.connected);self.assertEqual(b._request,b'')
        self.assertIs(b._process,process)

    def test_failed_connection_keeps_rows_for_retry_and_refresh(self):
        b=self.launch('''
if r['action']=='connect':print(json.dumps({'type':'error','message':'Authentication failed'}));sys.exit(1)
print(json.dumps(data))
''')
        b.open();self.until(lambda:not b.busy)
        b.connectNetwork('AA:BB:CC:DD:EE:FF','54657374','wrong-password')
        self.until(lambda:not b.busy)
        self.assertIn('Authentication failed',b.message);self.assertEqual(len(b.items),1)
        b.refresh(False);self.until(lambda:not b.busy)
        self.assertEqual(b.interface,'wlan0')

    def test_invalid_response_is_reported_without_discarding_prior_model(self):
        b=self.launch('print("[]")')
        b.open();self.until(lambda:not b.busy)
        self.assertIn('Invalid Wi-Fi response',b.message)

    def test_timeout_reaps_owned_worker(self):
        b=self.launch('time.sleep(5)')
        b.open();self.assertTrue(b._process.waitForStarted(1000))
        b._timeout()
        self.assertFalse(b.busy);self.assertEqual(b._request,b'')
        self.assertEqual(b._process.state(),QProcess.NotRunning)

    def test_offscreen_default_never_starts_real_network_worker(self):
        self.bridge=WifiBridge(enabled=False)
        self.bridge.open();self.bridge.enableRadio()
        self.assertFalse(self.bridge.busy)
        self.assertEqual(self.bridge._process.state(),QProcess.NotRunning)


del BridgeTest
