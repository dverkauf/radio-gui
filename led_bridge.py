"""One persistent QProcess; mode changes wait for confirmed worker cleanup."""
import json
import math
from pathlib import Path
import re
import sys
from PySide6.QtCore import QObject,Property,Signal,Slot,QProcess,QTimer

class LedBridge(QObject):
 changed=Signal()
 def __init__(self,parent=None,*,enabled=True,process_command=None):
  super().__init__(parent)
  self.enabled=enabled or process_command is not None
  self.command=process_command or [sys.executable,str(Path(__file__).with_name('led_worker.py'))]
  self._mode='off';self._state='off';self._message='LED off';self._brightness=.35;self._gain=6.;self._colour='#00ff80'
  self._safe=True;self._off_ack=False;self._pending=None;self._buffer=b'';self._error='';self._closing=False;self._power=None
  self._process=QProcess(self);self._process.setProcessChannelMode(QProcess.SeparateChannels)
  self._process.readyReadStandardOutput.connect(self._read);self._process.readyReadStandardError.connect(self._drain)
  self._process.finished.connect(self._finished);self._process.errorOccurred.connect(self._process_error)
  self._deadline=QTimer(self);self._deadline.setSingleShot(True);self._deadline.timeout.connect(self._timeout)
  self._defer=QTimer(self);self._defer.setSingleShot(True);self._defer.timeout.connect(self._start_pending)
 mode=Property(str,lambda self:self._mode,notify=changed)
 state=Property(str,lambda self:self._state,notify=changed)
 message=Property(str,lambda self:self._message,notify=changed)
 brightness=Property(float,lambda self:self._brightness,notify=changed)
 gain=Property(float,lambda self:self._gain,notify=changed)
 colour=Property(str,lambda self:self._colour,notify=changed)
 quiescent=Property(bool,lambda self:self._safe and self._process.state()==QProcess.NotRunning and self._pending is None,notify=changed)
 busy=Property(bool,lambda self:self._state in ('starting','stopping'),notify=changed)
 def setPowerBridge(self,power):self._power=power
 @Slot(str,float,float,str)
 def apply(self,mode,brightness,gain,colour):
  if self._closing:return
  if self._power and (self._power.busy or self._power.sleeping):
   self._message='Wake the radio before switching on the LED.';self.changed.emit();return
  if mode not in ('off','steady','music') or not math.isfinite(brightness) or not 0<=brightness<=1 or not math.isfinite(gain) or not 0<gain<=100 or not re.fullmatch(r'#[0-9a-fA-F]{6}',colour):
   self._message='Invalid LED settings.';self.changed.emit();return
  if not self.enabled:
   self._message='LED hardware is disabled in offscreen tests.';self.changed.emit();return
  self._mode=mode;self._brightness=brightness;self._gain=gain;self._colour=colour.lower()
  self._pending=None if mode=='off' else (mode,brightness,gain,colour)
  if self._process.state()!=QProcess.NotRunning:self._stop()
  elif self._safe:self._defer.start(0)
  else:self._message='Previous LED cleanup was not confirmed. Restart the GUI before retrying.'
  self.changed.emit()
 @Slot()
 def off(self):
  self._mode='off';self._pending=None;self._defer.stop()
  if self._process.state()!=QProcess.NotRunning:self._stop()
  elif self._safe:self._state='off';self._message='LED off'
  self.changed.emit()
 def _stop(self):
  self._state='stopping';self._message='Switching LED off…'
  self._process.closeWriteChannel();self._deadline.start(6000)
 def _start_pending(self):
  if self._closing or self._process.state()!=QProcess.NotRunning:return
  if not self._pending:
   self._state='off';self._message='LED off';self.changed.emit();return
  if not self._safe:return
  mode,b,g,c=self._pending;self._pending=None;self._active_mode=mode
  self._buffer=b'';self._off_ack=False;self._error='';self._safe=False
  self._state='starting';self._message='Starting LED…';self._deadline.start(15000)
  self._process.start(self.command[0],self.command[1:]+['--managed','--mode',mode,'--brightness',str(b),'--gain',str(g),'--colour',c])
  self.changed.emit()
 def _drain(self):
  if self._process.isOpen():self._process.readAllStandardError()
 def _read(self):
  if not self._process.isOpen():return
  self._buffer+=bytes(self._process.readAllStandardOutput())
  if len(self._buffer)>8192:self._protocol_error();return
  while b'\n' in self._buffer:
   line,self._buffer=self._buffer.split(b'\n',1)
   try:
    item=json.loads(line)
    if not isinstance(item,dict):raise ValueError()
    if item.get('type')=='ready' and item.get('mode')==self._active_mode:
     if self._state=='starting':self._state='running';self._message='Music reactive' if self._active_mode=='music' else 'Steady colour';self._deadline.stop()
    elif item.get('type')=='off':self._off_ack=True
    elif item.get('type')=='error' and isinstance(item.get('message'),str):self._error=item['message'][:400]
    else:raise ValueError()
   except (ValueError,TypeError,UnicodeError):self._protocol_error();return
   self.changed.emit()
 def _protocol_error(self):
  self._error='Invalid LED worker response.';self._pending=None;self._stop()
 def _finished(self,code,status):
  self._read();self._drain();self._deadline.stop()
  self._safe=self._off_ack
  stopping=self._state=='stopping'
  if not self._safe or self._error or code!=0 or status!=QProcess.NormalExit:
   self._pending=None;self._state='failed';self._mode='off'
   self._message=self._error or ('LED worker failed to confirm cleanup.' if not self._safe else 'LED worker exited unexpectedly.')
  else:
   self._state='off';self._message='LED off'
   if not stopping:self._mode='off'
   if self._pending:self._defer.start(0)
  self.changed.emit()
 def _process_error(self,error):
  if error==QProcess.FailedToStart:
   self._deadline.stop();self._safe=True;self._pending=None;self._state='failed';self._mode='off'
   self._message='Cannot start the LED worker.';self.changed.emit()
 def _timeout(self):
  if self._state=='starting':
   self._error='LED startup timed out.';self._pending=None;self._stop()
  else:
   self._error='LED cleanup timed out; hardware state is uncertain.';self._pending=None
   self._process.kill()
 def shutdown(self):
  self._closing=True;self._pending=None;self._defer.stop();self._deadline.stop()
  if self._process.state()!=QProcess.NotRunning:
   self._process.closeWriteChannel()
   if not self._process.waitForFinished(6000):self._process.kill();self._process.waitForFinished(1000)
