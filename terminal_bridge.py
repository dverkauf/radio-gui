"""Bounded command-shell transcript and private PTY, created only on explicit open."""
import codecs
import errno
import fcntl
import os
from pathlib import Path
import pty
import re
import signal
import struct
import subprocess
import sys
import termios
from PySide6.QtCore import QObject,Property,Signal,Slot,QSocketNotifier,QTimer

ANSI=re.compile(r'\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))')

def clean(text):
    return ''.join(c for c in ANSI.sub('',text).replace('\r','') if c in '\n\t' or ord(c)>=32 and ord(c)!=127)

class TerminalBridge(QObject):
    changed=Signal()
    def __init__(self,parent=None,*,enabled=True):
        super().__init__(parent);self.enabled=enabled;self.proc=None;self.fd=None;self.notifier=None
        self._output='';self._secret=False;self.decoder=codecs.getincrementaldecoder('utf-8')('replace')
        self.poll=QTimer(self);self.poll.setInterval(100);self.poll.timeout.connect(self._check)
    output=Property(str,lambda self:self._output,notify=changed)
    running=Property(bool,lambda self:self.proc is not None and self.proc.poll() is None,notify=changed)
    secret=Property(bool,lambda self:self._secret,notify=changed)
    @Slot()
    def open(self):
        if self.proc is not None and self.proc.poll() is None:return
        self.shutdown();self._output='';self._secret=False
        if not self.enabled:
            self._output='Terminal is disabled in offscreen tests.';self.changed.emit();return
        master,slave=pty.openpty()
        try:
            fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',18,100,0,0))
            env=os.environ.copy();env.update(TERM='dumb',HISTFILE='/dev/null',PS1='radio$ ',PROMPT_COMMAND='')
            self.proc=subprocess.Popen([sys.executable,'-I',str(Path(__file__).with_name('terminal_shell.py')),str(slave)],pass_fds=(slave,),env=env,cwd=Path.home(),start_new_session=True)
        except Exception:
            os.close(master);raise
        finally:os.close(slave)
        self.fd=master;os.set_blocking(master,False);self.decoder.reset()
        self.notifier=QSocketNotifier(master,QSocketNotifier.Read,self);self.notifier.activated.connect(self._read)
        self.poll.start();self.changed.emit()
    def _read(self,*_):
        if self.fd is None:return
        try:
            chunk=os.read(self.fd,8192)
            if not chunk:
                self.notifier.setEnabled(False);return
            self._output=(self._output+clean(self.decoder.decode(chunk)))[-65536:];self.changed.emit()
        except OSError as error:
            if error.errno in (errno.EIO,errno.EBADF):self.notifier.setEnabled(False)
            elif error.errno!=errno.EAGAIN:raise
    def _check(self):
        if self.fd is None:return
        try:secret=not bool(termios.tcgetattr(self.fd)[3]&termios.ECHO)
        except termios.error:secret=False
        if secret!=self._secret:self._secret=secret;self.changed.emit()
        if self.proc is not None and self.proc.poll() is not None:
            self._read();self._close_fd();self.poll.stop();self._output+='\n[Shell exited]\n';self.changed.emit()
    def _write(self,data):
        if self.fd is not None and self.proc and self.proc.poll() is None:
            try:os.write(self.fd,data)
            except OSError:pass
    @Slot(str)
    def submit(self,text):
        if len(text.encode('utf-8'))<=8192:self._write(text.encode('utf-8')+b'\r')
    @Slot(str,str)
    def key(self,name,text):
        keys={'tab':b'\t','up':b'\x1b[A','down':b'\x1b[B','left':b'\x1b[D','right':b'\x1b[C','interrupt':b'\x03','eof':b'\x04'}
        if name in keys and len(text.encode('utf-8'))<=8192:self._write(text.encode('utf-8')+keys[name])
    def _close_fd(self):
        if self.notifier:
            self.notifier.setEnabled(False);self.notifier.activated.disconnect(self._read);self.notifier.deleteLater();self.notifier=None
        if self.fd is not None:os.close(self.fd);self.fd=None
    @Slot()
    def shutdown(self):
        self.poll.stop()
        if self.proc and self.proc.poll() is None:
            for sig in (signal.SIGHUP,signal.SIGTERM,signal.SIGKILL):
                try:os.killpg(self.proc.pid,sig)
                except ProcessLookupError:break
                try:self.proc.wait(timeout=.5);break
                except subprocess.TimeoutExpired:continue
        self._close_fd();self.proc=None;self._secret=False;self.changed.emit()
