"""Installer policy/plan tests. Never call APT, systemctl, GPIO or the network."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from deployment.radio_installer import (Settings,Installer,PACKAGES,REMOVE,GUI_REF,CLI_REF,LIB_REF,
    REDSEA_REF,mono_unit,wifi_rule,boot_config,check_install_simulation,
    check_removal_simulation,removal_candidates,WAIT_AUDIO,MARKER)

class RadioInstallerTest(unittest.TestCase):
 def settings(self,**changes):
  values=dict(user='radio',home=Path('/home/radio'),uid=1000,projects=Path('/home/radio/projects'))
  return Settings(**dict(values,**changes))
 def test_validated_account_paths_and_target_prevent_command_injection(self):
  self.settings().validate()
  for change in (dict(user='root'),dict(user='radio;id'),dict(uid=0),dict(projects=Path('/tmp/a b')),
                 dict(projects=Path('/tmp/../etc')),dict(audio_target='sink\nExecStart=bad'),dict(gui_ref='main')):
   with self.subTest(change=change),self.assertRaises(ValueError):self.settings(**change).validate()
 def test_package_list_preserves_runtime_and_avoids_removed_metapackages(self):
  self.assertFalse(set(PACKAGES)&set(REMOVE))
  self.assertFalse({'rpd-common','rpd-wayland-core','rpd-x-core'}&set(PACKAGES))
  for p in ('python3-numpy','python3-lgpio','python3-gi','rtkit','welle.io','rtl-sdr','chromium','openbox','tigervnc-standalone-server','pipewire','wireplumber','libspa-0.2-bluetooth','wf-panel-pi','lightdm'):
   self.assertIn(p,PACKAGES)
 def test_mono_route_is_explicit_and_never_falls_back(self):
  unit=mono_unit('alsa_output.example')
  self.assertIn('"target.object":"alsa_output.example"',unit)
  self.assertIn('"node.dont-fallback":true',unit)
  self.assertIn('"audio.position":["FL"]',unit)
  self.assertIn('"audio.position":["MONO"]',unit)
  self.assertIn('ExecStartPre=',unit)
  self.assertNotIn('sudo',unit)
  compile(WAIT_AUDIO,'wait-audio','exec')
 def test_wifi_rule_is_scoped_to_account_and_four_actions(self):
  rule=wifi_rule('radio')
  self.assertIn('subject.user !== "radio"',rule)
  self.assertEqual(rule.count('org.freedesktop.NetworkManager.'),4)
  self.assertNotIn('settings.modify.system',rule)
 def test_boot_changes_are_global_idempotent_and_preserve_network(self):
  before='[pi5]\ndtoverlay=vc4-kms-v3d\n[all]\ndtparam=audio=on\n# wifi preserved\n'
  after=boot_config(before)
  self.assertTrue(after.startswith(before))
  self.assertEqual(after.count('dtoverlay=vc4-kms-v3d'),1)
  self.assertNotIn('disable-bt',after)
  self.assertEqual(boot_config(after),after)
  fresh=boot_config('[all]\ndtparam=audio=on\n')
  self.assertEqual(boot_config(fresh),fresh)
  self.assertEqual(boot_config(boot_config(before,True),True),boot_config(before,True))
  self.assertIn('dtoverlay=disable-bt',boot_config(before,True))
  with self.assertRaises(ValueError):boot_config('dtoverlay=vc4-fkms-v3d\n')
 def test_package_purge_aborts_on_extra_dependency_removal(self):
  check_removal_simulation('Purg cloud-init [1]\n',{'cloud-init'})
  with self.assertRaises(RuntimeError):check_removal_simulation('Remv openbox [1]\n',{'cloud-init'})
  self.assertEqual(removal_candidates(['cups','openbox','nfs-common']),['cups','nfs-common'])
 def test_package_install_blocks_unwanted_stack_and_removals(self):
  check_install_simulation('Inst chromium [1]\n')
  for text in ('Inst rpd-common (1)\n','Inst cups:arm64 (1)\n','Remv pipewire [1]\n'):
   with self.assertRaises(RuntimeError):check_install_simulation(text)
 def test_user_config_is_create_only_and_conflicts_are_preserved(self):
  installer=Installer(self.settings(),Path(__file__).parent,True)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'config.json';p.write_text('{"presets":"keep"}')
   installer.write(p,'{}',create_only=True)
   self.assertEqual(p.read_text(),'{"presets":"keep"}')
   with self.assertRaises(RuntimeError):installer.write(p,'{}')
   self.assertEqual(p.read_text(),'{"presets":"keep"}')
   link=Path(d)/'link';link.symlink_to(p)
   with self.assertRaises(RuntimeError):installer.write(link,'{}',create_only=True)
 def test_plan_never_executes_commands_or_writes_files(self):
  installer=Installer(self.settings(),Path(__file__).parent)
  with patch('subprocess.run',side_effect=AssertionError('Plan executed command')),patch('pathlib.Path.write_text',side_effect=AssertionError('Plan wrote file')),contextlib.redirect_stdout(io.StringIO()) as output:
   installer.packages();installer.sources()
   installer.write('/etc/test','data',root=True)
  text=output.getvalue()
  self.assertIn('composer install --no-dev',text)
  self.assertNotIn('composer update',text)
  self.assertNotIn('autoremove',text)
  self.assertIn(REDSEA_REF,text);self.assertIn(CLI_REF,text);self.assertIn(LIB_REF,text)
  self.assertIn('--detach',text)
 def test_generated_desktop_xml_is_parseable_and_uses_private_paths(self):
  import xml.etree.ElementTree as ET
  installer=Installer(self.settings(),Path(__file__).parent)
  files={}
  def collect(path,content,**kwargs):files[str(path)]=content
  with patch.object(installer,'write',side_effect=collect):installer.desktop()
  for path,content in files.items():
   if path.endswith('.xml'):ET.fromstring(content)
   self.assertNotIn('/etc/xdg/labwc',path)
  self.assertIn('autologin-user=radio',files['/etc/lightdm/lightdm.conf.d/60-la-calma-session.conf'])
  self.assertIn('/usr/bin/labwc -C /etc/la-calma/labwc',files['/usr/share/wayland-sessions/la-calma.desktop'])
 def test_audio_waiter_selects_only_named_sink_as_default(self):
  import json,subprocess,sys
  sink={'id':81,'info':{'props':{'node.name':'radio_mono','media.class':'Audio/Sink'}}}
  other={'id':58,'info':{'props':{'node.name':'hardware','media.class':'Audio/Sink'}}}
  response=subprocess.CompletedProcess(['pw-dump'],0,stdout=json.dumps([other,sink]).encode())
  with patch('subprocess.run',return_value=response) as run,patch.object(sys,'argv',['wait','radio_mono','--set-default']):
   with self.assertRaises(SystemExit) as result:exec(compile(WAIT_AUDIO,'wait-audio','exec'),{})
   self.assertEqual(result.exception.code,0)
   self.assertEqual(run.call_args_list[-1].args[0],['wpctl','set-default','81'])
 def test_full_plan_does_not_restart_gui_or_network_or_reboot(self):
  # Snapshot paths are provided by the checked-out GUI repository.
  source=Path(__file__).parent
  if not (source/'deployment/desktop-fallback').exists():
   source=source.parent/'source'
  installer=Installer(self.settings(),source)
  with patch('subprocess.run',side_effect=AssertionError('Plan executed command')),contextlib.redirect_stdout(io.StringIO()) as output:
   installer.install()
  text=output.getvalue()
  self.assertIn('enable-linger radio',text)
  self.assertIn('50-plymouth', (source/'install_display_mode.py').read_text())
  commands='\n'.join(line for line in text.splitlines() if line.startswith('$ '))
  self.assertNotIn(' restart ',commands);self.assertNotIn('sudo reboot',commands)
  self.assertNotIn(' enable --now',text)
  self.assertIn('la-calma-audio-default.service',text)
  self.assertIn('filter-chain.service',text)
