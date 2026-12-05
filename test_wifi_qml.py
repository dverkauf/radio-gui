"""Native settings scene and password editor checks; no NetworkManager access."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from test_power_qml import PowerQmlTest

ROOT=Path(__file__).resolve().parent


class WifiQmlTest(unittest.TestCase):
    run_scene=PowerQmlTest.run_scene

    def test_settings_button_in_logo_menu_does_not_request_shutdown(self):
        self.run_scene('PowerMenu {opened:true;onSettingsRequested:parent.hits+=1}', '''
Input.mouseClick(view,Qt.LeftButton,Qt.NoModifier,QPoint(920,200))
assert root.property('hits')==1
assert power.shutdowns==0 and power.standbys==0
''')

    def test_settings_password_uses_existing_keyboard_and_clears_on_close(self):
        with tempfile.TemporaryDirectory() as directory:
            qml=Path(directory)/'settings.qml'
            qml.write_text('import QtQuick\nimport "'+ROOT.as_uri()+'"\nSettings {width:1280;height:720;opened:true;\n property bool testPasswordMasked: false\n function findPassword(item) {\n  if (item.objectName === "wifiPassword") return item\n  for (let child of item.children) {\n   let found = findPassword(child)\n   if (found) return found\n  }\n  return null\n }\n function checkPasswordMask() {\n  let field = findPassword(this)\n  testPasswordMasked = field !== null && field.echoMode === TextInput.Password\n }\n Component.onCompleted:choose(wifiBridge.items[0])}')
            script=Path(directory)/'check.py'
            script.write_text('''import sys
sys.path.insert(0,'''+repr(str(ROOT))+''')
from PySide6.QtCore import QObject,Property,Signal,Slot,QUrl,QMetaObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from keyboard_editor import KeyboardEditor
class Wifi(QObject):
 changed=Signal()
 busy=Property(bool,lambda self:False,notify=changed)
 items=Property('QVariantList',lambda self:[dict(key='AA:BB:CC:DD:EE:FF',ssid='54657374',name='עברית Ελληνικά',signal=75,security='WPA2 personal',key_mgmt='wpa-psk',supported=True,active=False)],notify=changed)
 interfaces=Property('QVariantList',lambda self:['wlan0'],notify=changed)
 interface=Property(str,lambda self:'wlan0',notify=changed)
 radioEnabled=Property(bool,lambda self:True,notify=changed)
 hardwareEnabled=Property(bool,lambda self:True,notify=changed)
 connected=Property(bool,lambda self:False,notify=changed)
 network=Property(str,lambda self:'',notify=changed)
 address=Property(str,lambda self:'',notify=changed)
 state=Property(str,lambda self:'Not connected',notify=changed)
 internet=Property(str,lambda self:'Not checked',notify=changed)
 message=Property(str,lambda self:'Select a network',notify=changed)
app=QGuiApplication([])
wifi=Wifi();editor=KeyboardEditor(app);view=QQuickView()
view.rootContext().setContextProperty('wifiBridge',wifi)
view.rootContext().setContextProperty('keyboardEditor',editor)
view.setSource(QUrl.fromLocalFile('''+repr(str(qml))+'''))
assert view.status()==QQuickView.Ready,str(view.errors())
view.show();view.requestActivate();app.processEvents()
root=view.rootObject();field=root.findChild(QObject,'wifiPassword')
assert field is not None and field.property('enabled')
field.setProperty('focus',True);app.processEvents()
editor.setTarget(field)
assert editor.commit('test-password')
assert field.property('text')=='test-password'
assert QMetaObject.invokeMethod(root,'checkPasswordMask')
assert root.property('testPasswordMasked') is True
assert QMetaObject.invokeMethod(root,'resetSelection')
assert field.property('text')==''
view.rootContext().setContextProperty('wifiBridge',None)
view.rootContext().setContextProperty('keyboardEditor',None)
app.processEvents();view.setSource(QUrl());view.close();app.processEvents()
''')
            result=subprocess.run([sys.executable,str(script)],env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software'),text=True,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertNotIn('TypeError:',result.stderr);self.assertNotIn('ReferenceError:',result.stderr)


del PowerQmlTest
