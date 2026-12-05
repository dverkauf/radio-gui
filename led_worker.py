#!/usr/bin/python3
"""Owned LED worker. Private stdin lifetime; stdout contains status JSON only."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time
import numpy as np
from music_led import capture_command,check_sink
from music_led_effect import MusicEffect,FRAME


def colour(value):
 if not isinstance(value,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',value):raise ValueError('Colour must be #RRGGBB')
 return tuple(int(value[i:i+2],16)/255 for i in (1,3,5))

def emit(kind,**values):print(json.dumps(dict(type=kind,**values)),flush=True)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--mode',choices=['music','steady'],required=True)
 p.add_argument('--brightness',type=float,default=.35);p.add_argument('--gain',type=float,default=6)
 p.add_argument('--colour',default='#00ff80');p.add_argument('--managed',action='store_true')
 args=p.parse_args();effect=MusicEffect(args.brightness,args.gain);rgb=colour(args.colour)
 runtime=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
 if not runtime.is_dir() or runtime.stat().st_uid!=os.getuid():raise RuntimeError('User runtime directory missing')
 fd=os.open(runtime/'la-calma-music-led.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);lock=os.fdopen(fd,'w')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:
  lock.close();emit('off')  # This worker never acquired the GPIO ownership lock.
  raise RuntimeError('LED is in use. Stop the standalone colour/music test first.')
 led=factory=process=None;off_ok=False
 def stop(*_):raise KeyboardInterrupt
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 try:
  if args.mode=='music':check_sink('radio_mono')
  from gpiozero import RGBLED
  from gpiozero.pins.lgpio import LGPIOFactory
  factory=LGPIOFactory()
  led=RGBLED(red=17,green=27,blue=22,active_high=False,initial_value=(0,0,0),pin_factory=factory)
  if args.mode=='music':
   process=subprocess.Popen(capture_command('radio_mono'),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=sys.stderr)
   os.set_blocking(process.stdout.fileno(),False)
  else:led.value=tuple(c*args.brightness for c in rgb)
  ready=args.mode=='steady'
  if ready:emit('ready',mode=args.mode)
  last_data=last_step=time.monotonic();buffer=b''
  while True:
   readers=([sys.stdin] if args.managed else [])+([process.stdout] if process else [])
   readable,_,_=select.select(readers,[],[],.1) if readers else ([],[],[])
   if not readers:time.sleep(.1)
   if args.managed and sys.stdin in readable:
    # No command protocol is required: GUI closes stdin to end this session.
    data=os.read(sys.stdin.fileno(),256)
    if not data:break
    raise RuntimeError('Unexpected LED worker input')
   now=time.monotonic()
   if process and process.stdout in readable:
    data=os.read(process.stdout.fileno(),65536)
    if not data:raise RuntimeError('Audio monitor exited. Recover radio-mono.service and select Music again.')
    buffer+=data;last_data=now;size=FRAME*4
    if len(buffer)>=size:
     count=len(buffer)//size;frame=buffer[(count-1)*size:count*size];buffer=buffer[count*size:]
     result=effect.step(np.frombuffer(frame,dtype='<f4'),now-last_step);last_step=now;led.value=result['rgb']
     if not ready:ready=True;emit('ready',mode=args.mode)
   if process and now-last_data>.5:led.off()
   if process and now-last_data>10:raise RuntimeError('No monitor samples. Recover audio, then select Music again.')
   if process and process.poll() is not None:raise RuntimeError('Audio monitor stopped.')
 except KeyboardInterrupt:pass
 finally:
  signal.signal(signal.SIGTERM,signal.SIG_IGN);signal.signal(signal.SIGINT,signal.SIG_IGN)
  # Only emit off after GPIO shutdown and capture-child reaping have succeeded.
  try:
   if led is not None:led.off();led.close()
   if factory is not None:factory.close()
   off_ok=True
  finally:
   if process:
    if process.poll() is None:
     process.terminate()
     try:process.wait(timeout=3)
     except subprocess.TimeoutExpired:process.kill();process.wait(timeout=2)
    process.stdout.close()
   lock.close()
  if off_ok:emit('off')

if __name__=='__main__':
 try:main()
 except Exception as error:
  emit('error',message=str(error)[:400]);raise SystemExit(1)
