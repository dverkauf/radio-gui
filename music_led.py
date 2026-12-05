#!/usr/bin/python3
"""Read radio_mono output monitor and drive the verified common-anode RGB LED."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time
import numpy as np
from music_led_effect import MusicEffect,RATE,FRAME

def capture_command(target):
 props={'stream.capture.sink':True,'stream.monitor':True,'node.dont-fallback':True,
        'node.dont-reconnect':True,'node.name':'la_calma_music_light','media.role':'DSP'}
 return ['pw-record','--raw','--format','f32','--rate',str(RATE),'--channels','1',
         '--channel-map','MONO','--latency','40ms','--target',target,'--properties',json.dumps(props),'-']

def check_sink(target):
 result=subprocess.run(['pw-dump'],capture_output=True,timeout=5,check=True)
 if len(result.stdout)>16*1024*1024:raise RuntimeError('Audio inventory too large')
 if not any(o.get('info',{}).get('props',{}).get('node.name')==target and
            o.get('info',{}).get('props',{}).get('media.class')=='Audio/Sink' for o in json.loads(result.stdout)):
  raise RuntimeError('Requested audio sink is unavailable: '+target)

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--target',default='radio_mono')
 parser.add_argument('--brightness',type=float,default=.35,help='Maximum PWM duty 0..1; default .35')
 parser.add_argument('--gain',type=float,default=6.,help='Analysis sensitivity only, not audio volume')
 parser.add_argument('--seconds',type=int,default=300,help='Duration; 0 until Ctrl+C')
 parser.add_argument('--dry-run',action='store_true',help='Analyse sink audio without touching GPIO')
 args=parser.parse_args()
 if args.seconds<0:parser.error('--seconds must be >=0')
 effect=MusicEffect(args.brightness,args.gain)
 runtime=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
 if not runtime.is_dir() or runtime.stat().st_uid!=os.getuid():raise RuntimeError('User runtime directory missing')
 fd=os.open(runtime/'la-calma-music-led.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);lock=os.fdopen(fd,'w')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:lock.close();raise RuntimeError('A music-light process is already running')
 led=factory=process=None
 def stop(*_):raise KeyboardInterrupt
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 try:
  check_sink(args.target)
  if not args.dry_run:
   from gpiozero import RGBLED
   from gpiozero.pins.lgpio import LGPIOFactory
   factory=LGPIOFactory()
   led=RGBLED(red=17,green=27,blue=22,active_high=False,initial_value=(0,0,0),pin_factory=factory)
  process=subprocess.Popen(capture_command(args.target),stdout=subprocess.PIPE,stderr=None,stdin=subprocess.DEVNULL)
  os.set_blocking(process.stdout.fileno(),False)
  start=last_data=last_report=time.monotonic();buffer=b'';last_step=start
  print(f'Music light: monitoring {args.target}; brightness cap {args.brightness:.0%}; Ctrl+C stops.',flush=True)
  while not args.seconds or time.monotonic()-start<args.seconds:
   ready,_,_=select.select([process.stdout],[],[],.1);now=time.monotonic()
   if ready:
    chunk=os.read(process.stdout.fileno(),65536)
    if not chunk:raise RuntimeError('Audio monitor exited; LED switched off. Check radio-mono.service.')
    buffer+=chunk;last_data=now;size=FRAME*4
    if len(buffer)>=size:
     count=len(buffer)//size;frame=buffer[(count-1)*size:count*size];buffer=buffer[count*size:]
     result=effect.step(np.frombuffer(frame,dtype='<f4'),now-last_step);last_step=now
     if led is not None:led.value=result['rgb']
     if now-last_report>=2:
      print('audio_rms={:.5f} energy={:.2f} rgb=({:.2f},{:.2f},{:.2f})'.format(result['rms'],result['energy'],*result['rgb']),flush=True);last_report=now
   if now-last_data>.5 and led is not None:led.off()
   if now-last_data>10:raise RuntimeError('No monitor samples for 10 seconds; LED switched off.')
   if process.poll() is not None:raise RuntimeError('Audio monitor stopped; LED switched off.')
 except KeyboardInterrupt:print('\nStopped.',flush=True)
 finally:
  signal.signal(signal.SIGTERM,signal.SIG_IGN);signal.signal(signal.SIGINT,signal.SIG_IGN)
  try:
   if led is not None:led.off();led.close()
  finally:
   if factory is not None:factory.close()
   if process is not None:
    if process.poll() is None:
     process.terminate()
     try:process.wait(timeout=3)
     except subprocess.TimeoutExpired:process.kill();process.wait(timeout=2)
    process.stdout.close()
   lock.close()
  print('LED off; audio monitor closed.',flush=True)

if __name__=='__main__':
 try:main()
 except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
  print('Music light: '+str(error),file=sys.stderr);raise SystemExit(1)
