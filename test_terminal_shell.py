import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import sys
import time
import unittest

class TerminalShellTest(unittest.TestCase):
 def test_unicode_command_interrupt_and_exit(self):
  master,slave=pty.openpty()
  process=subprocess.Popen([sys.executable,'-I',str(Path(__file__).with_name('terminal_shell.py')),str(slave)],pass_fds=(slave,),start_new_session=True,env=dict(os.environ,TERM='dumb',PS1='test$ ',HISTFILE='/dev/null'))
  os.close(slave)
  pending=b''
  def until(needle):
   nonlocal pending
   data=pending;deadline=time.monotonic()+5
   while needle not in data and time.monotonic()<deadline:
    if select.select([master],[],[],.1)[0]:data+=os.read(master,8192)
   self.assertIn(needle,data)
   pending=data.split(needle,1)[1]
  try:
   until(b'test$ ')
   os.write(master,b"printf '\\u03b1\\u03b2\\u03b3\\n'\n");until('αβγ'.encode());until(b'test$ ')
   os.write(master,b'sleep 20\n');time.sleep(.15);os.write(master,b'\x03');until(b'test$ ')
   os.write(master,b'exit\n');process.wait(timeout=5)
  finally:
   if process.poll() is None:os.killpg(process.pid,signal.SIGKILL);process.wait()
   os.close(master)
