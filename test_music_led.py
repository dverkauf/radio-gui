import json
import unittest
import numpy as np
from music_led_effect import MusicEffect,RATE,FRAME
from music_led import capture_command
class MusicLedTest(unittest.TestCase):
 def tone(self,amplitude=.1,freq=100):return amplitude*np.sin(2*np.pi*freq*np.arange(FRAME)/RATE)
 def test_silence_is_off(self):
  e=MusicEffect();e.step(self.tone());self.assertEqual(e.step(np.zeros(FRAME))['rgb'],(0.,0.,0.))
 def test_output_is_finite_and_never_exceeds_brightness_cap(self):
  e=MusicEffect(.2);rng=np.random.default_rng(42)
  for _ in range(250):self.assertTrue(all(np.isfinite(x) and 0<=x<=.2 for x in e.step(rng.normal(size=FRAME))['rgb']))
 def test_invalid_audio_goes_dark(self):self.assertEqual(MusicEffect().step(np.full(FRAME,np.nan))['rgb'],(0.,0.,0.))
 def test_disabled_brightness_is_off(self):self.assertEqual(MusicEffect(0).step(self.tone())['rgb'],(0.,0.,0.))
 def test_onset_pulse_decays_for_constant_tone(self):
  e=MusicEffect();first=max(e.step(self.tone())['rgb'])
  for _ in range(30):result=e.step(self.tone())
  self.assertLess(max(result['rgb']),first*.5)
 def test_new_attack_after_silence_produces_pulse(self):
  e=MusicEffect()
  for _ in range(50):e.step(np.zeros(FRAME))
  self.assertTrue(e.step(self.tone())['onset'])
 def test_energy_changes_colour_gradually(self):
  e=MusicEffect();start=e.hue
  for _ in range(500):e.step(self.tone(.3))
  self.assertLess(e.hue,start-.1)
 def test_rejects_bad_limits(self):
  for cap in (-1,2,float('nan')):
   with self.assertRaises(ValueError):MusicEffect(cap)
 def test_sink_monitor_has_no_microphone_fallback(self):
  cmd=capture_command('radio_mono');props=json.loads(cmd[cmd.index('--properties')+1])
  self.assertTrue(props['stream.capture.sink']);self.assertTrue(props['node.dont-fallback'])
  self.assertTrue(props['node.dont-reconnect']);self.assertEqual(cmd[cmd.index('--target')+1],'radio_mono')

class MusicLedCleanupTest(unittest.TestCase):
 def test_monitor_failure_closes_owned_process(self):
  import os,signal,tempfile,sys
  from unittest.mock import patch
  import music_led
  read,write=os.pipe();os.write(write,np.zeros(FRAME,dtype='<f4').tobytes());os.close(write)
  class Peer:
   def __init__(self):self.stdout=os.fdopen(read,'rb');self.terminated=False;self.done=False
   def poll(self):return 0 if self.done else None
   def terminate(self):self.terminated=True
   def wait(self,timeout):self.done=True;return 0
  peer=Peer();handlers={s:signal.getsignal(s) for s in (signal.SIGINT,signal.SIGTERM)}
  try:
   with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'XDG_RUNTIME_DIR':d}),patch.object(sys,'argv',['music_led.py','--dry-run','--seconds','1']),patch.object(music_led,'check_sink'),patch.object(music_led.subprocess,'Popen',return_value=peer):
    with self.assertRaisesRegex(RuntimeError,'Audio monitor exited'):music_led.main()
   self.assertTrue(peer.terminated);self.assertTrue(peer.stdout.closed)
  finally:
   peer.stdout.close()
   for s,h in handlers.items():signal.signal(s,h)
