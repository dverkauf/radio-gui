"""Owned persistent worker process for NetworkManager settings, independent of audio."""
import json
from pathlib import Path
import sys
from PySide6.QtCore import QObject, Property, Signal, Slot, QProcess, QTimer


class WifiBridge(QObject):
    changed = Signal()

    def __init__(self, parent=None, *, enabled=True, process_command=None):
        super().__init__(parent)
        self._enabled = enabled or process_command is not None
        self._command = process_command or [sys.executable, str(Path(__file__).with_name('wifi_backend.py'))]
        self._busy = False
        self._message = ''
        self._data = dict(items=[], interfaces=[], interface='', enabled=False, hardware=False,
                          connected=False, network='', address='', state='Not checked', internet='')
        self._request = b''
        self._output = b''
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.SeparateChannels)
        self._process.started.connect(self._started)
        self._process.readyReadStandardOutput.connect(self._read)
        self._process.readyReadStandardError.connect(self._read_error)
        self._process.finished.connect(self._finished)
        self._process.errorOccurred.connect(self._error)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._timeout)

    busy = Property(bool, lambda self:self._busy, notify=changed)
    message = Property(str, lambda self:self._message, notify=changed)
    items = Property('QVariantList', lambda self:self._data['items'], notify=changed)
    interfaces = Property('QVariantList', lambda self:self._data['interfaces'], notify=changed)
    interface = Property(str, lambda self:self._data['interface'], notify=changed)
    radioEnabled = Property(bool, lambda self:self._data['enabled'], notify=changed)
    hardwareEnabled = Property(bool, lambda self:self._data['hardware'], notify=changed)
    connected = Property(bool, lambda self:self._data['connected'], notify=changed)
    network = Property(str, lambda self:self._data['network'], notify=changed)
    address = Property(str, lambda self:self._data['address'], notify=changed)
    state = Property(str, lambda self:self._data['state'], notify=changed)
    internet = Property(str, lambda self:self._data['internet'], notify=changed)

    @Slot()
    def open(self):
        self.refresh(False)

    @Slot(bool)
    def refresh(self, scan):
        self._start({'action':'scan' if scan else 'status','interface':self._data['interface']})

    @Slot(str)
    def selectInterface(self, interface):
        if not self._busy and interface in self._data['interfaces']:
            self._start({'action':'status','interface':interface})

    @Slot()
    def enableRadio(self):
        self._start({'action':'enable','interface':self._data['interface']})

    @Slot(str, str, str)
    def connectNetwork(self, key, ssid, password):
        if not any(row['key']==key and row['ssid']==ssid and row['supported'] for row in self._data['items']):
            self._message='Select a supported network from the latest scan.'
            self.changed.emit()
            return
        self._start({'action':'connect','interface':self._data['interface'],
                     'key':key,'ssid':ssid,'password':password})

    def _start(self, request):
        if self._busy:
            return
        if not self._enabled:
            self._message='Wi-Fi operations are disabled in offscreen tests.'
            self.changed.emit()
            return
        self._busy=True
        self._output=b''
        self._request=json.dumps(request,ensure_ascii=False).encode('utf-8')
        self._message={'status':'Reading Wi-Fi status…','scan':'Scanning nearby networks…',
                       'connect':'Connecting… SSH/VNC may disconnect.','enable':'Enabling Wi-Fi…'}[request['action']]
        self._timer.start(70000)
        self._process.start(self._command[0],self._command[1:])
        self.changed.emit()

    def _started(self):
        if self._busy:
            self._process.write(self._request)
            self._request=b''
            self._process.closeWriteChannel()

    def _read(self):
        if not self._process.isOpen():return
        chunk=bytes(self._process.readAllStandardOutput())
        if self._busy:
            self._output+=chunk
            if len(self._output)>262144:
                self._abort('Wi-Fi response exceeded its limit. Refresh status.')

    def _read_error(self):
        # Never forward worker diagnostics into gui.log: requests may include secrets.
        if self._process.isOpen():
            self._process.readAllStandardError()

    def _finished(self, code, status):
        if not self._busy:return
        self._read()
        if not self._busy:return
        self._timer.stop();self._busy=False;self._request=b''
        try:
            data=json.loads(self._output)
            if not isinstance(data,dict):raise ValueError()
            if code==0 and status==QProcess.NormalExit and data.get('type')=='wifi':
                if any(type(data.get(key)) is not bool for key in ('enabled','hardware','connected')):raise ValueError()
                if any(not isinstance(data.get(key),str) for key in ('interface','network','address','state','internet','message')):raise ValueError()
                if (not isinstance(data.get('interfaces'),list) or len(data['interfaces'])>32
                    or any(not isinstance(i,str) for i in data['interfaces'])):raise ValueError()
                if not isinstance(data.get('items'),list) or len(data['items'])>129:raise ValueError()
                for row in data['items']:
                    if not isinstance(row,dict) or any(not isinstance(row.get(k),str) for k in ('key','ssid','name','security','key_mgmt')):raise ValueError()
                    if type(row.get('signal')) is not int or not 0<=row['signal']<=100:raise ValueError()
                    if any(type(row.get(k)) is not bool for k in ('active','supported')):raise ValueError()
                self._data=data;self._message=data['message'] or 'Choose a network, then connect. Blank password reuses a saved profile.'
            elif data.get('type')=='error' and isinstance(data.get('message'),str):
                self._message=data['message']
            else:raise ValueError()
        except (ValueError,KeyError,TypeError,UnicodeError):
            self._message='Invalid Wi-Fi response. Refresh to check the current connection.'
        self._output=b''
        self.changed.emit()

    def _error(self, error):
        if self._busy and error==QProcess.FailedToStart:
            self._abort('Cannot start the Wi-Fi worker. Check the Python installation.')

    def _timeout(self):
        self._abort('Wi-Fi request timed out. The network may have changed; refresh status.')

    def _abort(self, message):
        self._busy=False;self._request=b'';self._output=b'';self._timer.stop()
        if self._process.state()!=QProcess.NotRunning:
            self._process.kill();self._process.waitForFinished(1500)
        self._read_error()
        if self._process.isOpen():
            self._process.readAllStandardOutput()
        self._message=message
        self.changed.emit()

    def shutdown(self):
        self._abort('Wi-Fi worker closed. A pending NetworkManager activation may continue.')
