"""Audio-driven colour and onset pulses. No audio devices or GPIO access on import."""
import colorsys
import math
import numpy as np
RATE=24000
FRAME=1024
class MusicEffect:
 def __init__(self,brightness=.35,gain=6.):
  if not math.isfinite(brightness) or not 0<=brightness<=1:raise ValueError('Brightness must be 0..1')
  if not math.isfinite(gain) or not 0<gain<=100:raise ValueError('Gain must be >0 and <=100')
  self.maximum=brightness;self.gain=gain;self.window=np.hanning(FRAME);self.freq=np.fft.rfftfreq(FRAME,1/RATE)
  self.previous=np.zeros(FRAME//2+1);self.flux_average=.00001;self.energy=0.;self.pulse=0.;self.hue=.58;self.cooldown=0.
 def step(self,samples,dt=FRAME/RATE):
  dt=max(.001,min(.25,float(dt)));x=np.asarray(samples,dtype=float)
  if x.shape!=(FRAME,):raise ValueError('Expected one mono audio frame')
  if not np.all(np.isfinite(x)):x=np.zeros(FRAME)
  x=np.clip(x,-1,1);x=x-x.mean();rms=float(np.sqrt(np.mean(x*x)));amplitude=rms*self.gain
  self.cooldown=max(0.,self.cooldown-dt)
  spectrum=np.abs(np.fft.rfft(x*self.window))/FRAME
  flux=float(np.maximum(spectrum-self.previous,0).sum());self.previous=spectrum
  onset=amplitude>.003 and flux>max(.0005,self.flux_average*1.7) and self.cooldown==0
  self.flux_average+=(flux-self.flux_average)*(1-math.exp(-dt/1.5));self.pulse*=math.exp(-dt/.16)
  if onset:self.pulse=1.;self.cooldown=.18
  self.energy+=(min(1.,amplitude*4)-self.energy)*(1-math.exp(-dt/3))
  total=max(float(spectrum.sum()),1e-12)
  bass=float(spectrum[(self.freq>=40)&(self.freq<250)].sum())/total
  treble=float(spectrum[self.freq>2500].sum())/total
  target_hue=max(0.,min(.72,.60-.52*self.energy+.10*treble-.08*bass))
  self.hue+=(target_hue-self.hue)*(1-math.exp(-dt/4))
  if amplitude<.0005:self.pulse=0.;value=0.
  else:value=self.maximum*min(1.,math.sqrt(amplitude/.10))*(.18+.82*self.pulse)
  return dict(rgb=tuple(float(v) for v in colorsys.hsv_to_rgb(self.hue,.9,value)),rms=rms,onset=bool(onset),energy=self.energy)
