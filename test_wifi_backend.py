"""NetworkManager tests with a fake bus; no host Wi-Fi or real passwords."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from wifi_backend import WifiOperations, WifiError, ROOT, SERVICE, DEVICE, WIRELESS, AP, PROFILE, ACTIVE, security

DEV=ROOT+'/Devices/1';AP1=ROOT+'/AccessPoint/1';NEW=ROOT+'/Settings/99';ACT=ROOT+'/ActiveConnection/99'
PASSWORD='test-only-password'


class FakeBus:
    def __init__(self):
        self.calls=[];self.profiles={};self.fail=False;self.save_fail=False;self.mode=2
        self.state=30;self.active='/';self.strength=80;self.ap_state=2;self.scan=10
        self.rsn=0x100;self.privacy=1
        self.radio=True;self.ap_ssid='עברית Ελληνικά'.encode()
    def v(self,signature,value):return value
    def props(self,path,interface):
        self.calls.append(('props',path,interface))
        if path==ROOT:return dict(WirelessEnabled=self.radio,WirelessHardwareEnabled=True,Connectivity=4)
        if interface==DEVICE:return dict(DeviceType=2,Interface='wlan0',State=self.state,Ip4Config='/')
        if interface==WIRELESS:return dict(Mode=self.mode,ActiveAccessPoint=self.active,LastScan=self.scan)
        if interface==AP:return dict(Ssid=self.ap_ssid,Flags=self.privacy,WpaFlags=0,RsnFlags=self.rsn,Mode=2,HwAddress='AA:BB:CC:DD:EE:FF',Strength=self.strength)
        if interface==ACTIVE:return {'State':4 if self.fail else self.ap_state}
        raise AssertionError((path,interface))
    def call(self,path,interface,method,signature='',args=()):
        self.calls.append((method,path,signature,copy.deepcopy(args)))
        if method=='GetDevices':return ([DEV],)
        if method=='GetAccessPoints':return ([AP1],)
        if method=='RequestScan':self.scan+=1;return ()
        if method=='ListConnections':return (list(self.profiles),)
        if method=='GetSettings':return (copy.deepcopy(self.profiles[path]),)
        if method=='AddAndActivateConnection2':
            self.profiles[NEW]=copy.deepcopy(args[0]);self.active=AP1;self.state=100
            return NEW,ACT,{}
        if method=='ActivateConnection':self.active=AP1;self.state=100;return (ACT,)
        if method=='UpdateUnsaved':self.profiles[path]=copy.deepcopy(args[0]);return ()
        if method=='Save':
            if self.save_fail:raise WifiError('NetworkManager denied access.')
            return ()
        if method=='Delete':del self.profiles[path];self.active='/';self.state=30;return ()
        if method=='Set':self.radio=args[2];return ()
        raise AssertionError((path,interface,method,signature,args))


class WifiBackendTest(unittest.TestCase):
    def setUp(self):self.bus=FakeBus();self.ops=WifiOperations(self.bus,user='radio-test')
    def request(self,**values):
        data=dict(action='connect',interface='wlan0',key='AA:BB:CC:DD:EE:FF',ssid=self.bus.ap_ssid.hex(),password=PASSWORD)
        data.update(values);return data
    def methods(self):return [row[0] for row in self.bus.calls if row[0]!='props']

    def test_status_is_readonly_and_preserves_unicode(self):
        result=self.ops.run(dict(action='status'))
        self.assertEqual(result['items'][0]['name'],'עברית Ελληνικά')
        self.assertEqual(result['interface'],'wlan0');self.assertFalse(result['connected'])
        self.assertFalse(any(m in self.methods() for m in ('Set','RequestScan','AddAndActivateConnection2','ActivateConnection','Save','Delete')))

    def test_scan_requests_only_selected_wireless_adapter(self):
        result=self.ops.run(dict(action='scan',interface='wlan0'))
        self.assertEqual(result['items'][0]['signal'],80)
        self.assertIn('RequestScan',self.methods());self.assertNotIn('ActivateConnection',self.methods())

    def test_new_password_uses_memory_profile_then_saves_after_activation(self):
        result=self.ops.run(self.request());self.assertTrue(result['connected'])
        add=next(row for row in self.bus.calls if row[0]=='AddAndActivateConnection2')
        self.assertEqual(add[3][3],{'persist':'memory'})
        self.assertFalse(add[3][0]['connection']['autoconnect'])
        self.assertEqual(add[3][0]['connection']['permissions'],['user:radio-test:'])
        self.assertEqual(add[3][0]['802-11-wireless-security']['psk'],PASSWORD)
        self.assertTrue(self.bus.profiles[NEW]['connection']['autoconnect'])
        self.assertLess(self.methods().index('UpdateUnsaved'),self.methods().index('Save'))
        self.assertNotIn(PASSWORD,json.dumps(result))

    def test_saved_connection_is_reused_without_requesting_secrets(self):
        self.bus.profiles['/saved']={'connection':{'type':'802-11-wireless'},
            '802-11-wireless':{'ssid':self.bus.ap_ssid},'802-11-wireless-security':{'key-mgmt':'wpa-psk'}}
        result=self.ops.run(self.request(password=''));self.assertTrue(result['connected'])
        self.assertIn('ActivateConnection',self.methods())
        self.assertNotIn('AddAndActivateConnection2',self.methods());self.assertNotIn('GetSecrets',self.methods())

    def test_failed_activation_removes_only_new_profile_and_preserves_saved_profile(self):
        self.bus.profiles['/saved']={'important':'keep'};self.bus.fail=True
        with self.assertRaises(WifiError):self.ops.run(self.request())
        self.assertEqual(self.bus.profiles,{'/saved':{'important':'keep'}});self.assertNotIn('Save',self.methods())

    def test_save_failure_reports_connected_but_not_remembered(self):
        self.bus.save_fail=True
        result=self.ops.run(self.request());self.assertTrue(result['connected'])
        self.assertIn('could not be saved',result['message']);self.assertNotIn('Delete',self.methods())

    def test_stale_network_identity_is_rejected_before_activation(self):
        with self.assertRaises(WifiError):self.ops.run(self.request(ssid='00'))
        self.assertNotIn('AddAndActivateConnection2',self.methods())

    def test_existing_hotspot_is_not_reconfigured(self):
        self.bus.mode=3
        with self.assertRaisesRegex(WifiError,'hotspot'):self.ops.run(self.request())
        self.assertNotIn('ActivateConnection',self.methods());self.assertNotIn('AddAndActivateConnection2',self.methods())

    def test_invalid_password_and_unrecognized_action_have_no_network_changes(self):
        for password in ('short','bad\npassword','a'*65):
            with self.subTest(password=password):
                with self.assertRaises(WifiError):self.ops.run(self.request(password=password))
        with self.assertRaises(WifiError):self.ops.run({'action':'disconnect'})
        self.assertNotIn('AddAndActivateConnection2',self.methods())

    def test_security_modes_reject_enterprise_and_accept_personal(self):
        self.assertEqual(security({'Flags':0,'RsnFlags':0,'WpaFlags':0})[0],'')
        self.assertEqual(security({'Flags':1,'RsnFlags':0x400})[0],'sae')
        self.assertFalse(security({'Flags':1,'RsnFlags':0x200})[2]);self.assertFalse(security({'Flags':1})[2])

    def test_enable_does_not_disable_other_networking(self):
        self.bus.radio=False;result=self.ops.run({'action':'enable'});self.assertTrue(result['enabled'])
        self.assertEqual(next(row for row in self.bus.calls if row[0]=='Set')[3],(SERVICE,'WirelessEnabled',True))

    def test_worker_rejects_bad_protocol_before_opening_system_bus(self):
        for value in ('not json','[]','{"action":"poweroff"}','x'*8193):
            result=subprocess.run([sys.executable,str(Path(__file__).with_name('wifi_backend.py'))],input=value,text=True,capture_output=True,timeout=5)
            self.assertEqual(result.returncode,1);self.assertEqual(json.loads(result.stdout)['type'],'error')
            self.assertNotIn('Traceback',result.stderr)

    def test_real_glib_encodes_nested_settings_without_using_system_bus(self):
        try:
            from gi.repository import GLib
        except ImportError:
            self.skipTest('System Python GObject bindings required for wire-format check')
        class Variants(FakeBus):
            def v(self, signature, value):return GLib.Variant(signature,value)
        bus=Variants();ops=WifiOperations(bus,user='radio-test')
        settings=ops.settings('wlan0',b'Test','wpa-psk',PASSWORD)
        wire=GLib.Variant('(a{sa{sv}}ooa{sv})',(settings,DEV,AP1,{'persist':GLib.Variant('s','memory')}))
        decoded=wire.unpack()
        self.assertEqual(decoded[0]['802-11-wireless-security']['psk'],PASSWORD)
        self.assertEqual(bytes(decoded[0]['802-11-wireless']['ssid']),b'Test')
        self.assertEqual(decoded[0]['connection']['permissions'],['user:radio-test:'])
        # Also verify GetAll results are recursively unpacked into ordinary Python values.
        properties=GLib.Variant('(a{sv})',({'Ssid':GLib.Variant('ay',b'Test'),'Strength':GLib.Variant('y',50)},)).unpack()[0]
        self.assertEqual(bytes(properties['Ssid']),b'Test');self.assertEqual(properties['Strength'],50)


    def test_open_network_connection_has_no_security_secret(self):
        self.bus.rsn=0;self.bus.privacy=0
        result=self.ops.run(self.request(password=''))
        self.assertTrue(result['connected'])
        self.assertNotIn('802-11-wireless-security',self.bus.profiles[NEW])

    def test_timeout_removes_only_new_profile(self):
        from itertools import count
        self.bus.ap_state=1
        ops=WifiOperations(self.bus,clock=count(0,20).__next__,sleep=lambda _:None,user='radio-test')
        with self.assertRaisesRegex(WifiError,'timed out'):ops.run(self.request())
        self.assertNotIn(NEW,self.bus.profiles)
        self.assertNotIn('Save',self.methods())


    def test_raw_daemon_errors_cannot_expose_credentials(self):
        try:
            from gi.repository import Gio, GLib
        except ImportError:
            self.skipTest('System Python GObject bindings required')
        import time
        from types import SimpleNamespace
        from wifi_backend import GioBus
        bus=GioBus.__new__(GioBus)
        bus.Gio,bus.GLib=Gio,GLib
        bus.deadline=time.monotonic()+5
        def denied(*args,**kwargs):raise GLib.Error('Permission denied: '+PASSWORD)
        bus.bus=SimpleNamespace(call_sync=denied)
        with self.assertRaises(WifiError) as failure:bus.call(ROOT,SERVICE,'GetDevices')
        self.assertNotIn(PASSWORD,str(failure.exception))
        self.assertIn('denied access',str(failure.exception))

    def test_scan_does_not_disturb_adapter_in_hotspot_mode(self):
        self.bus.mode=3
        result=self.ops.run({'action':'scan','interface':'wlan0'})
        self.assertEqual(result['items'],[])
        self.assertIn('hotspot',result['message'])
        self.assertNotIn('RequestScan',self.methods())
