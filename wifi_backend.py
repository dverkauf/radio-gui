#!/usr/bin/python3
"""Bounded NetworkManager D-Bus worker. Secrets arrive on stdin, never in argv/files."""
from __future__ import annotations
import json
import os
import pwd
import re
import sys
import time
import uuid

SERVICE = 'org.freedesktop.NetworkManager'
ROOT = '/org/freedesktop/NetworkManager'
PROPERTIES = 'org.freedesktop.DBus.Properties'
DEVICE = SERVICE + '.Device'
WIRELESS = DEVICE + '.Wireless'
AP = SERVICE + '.AccessPoint'
PROFILE = SERVICE + '.Settings.Connection'
ACTIVE = SERVICE + '.Connection.Active'


class WifiError(RuntimeError):
    """Only deliberately non-secret user-facing messages cross the worker protocol."""


class GioBus:
    def __init__(self):
        try:
            import gi
            gi.require_version('Gio', '2.0')
            from gi.repository import Gio, GLib
        except (ImportError, ValueError):
            raise WifiError('Wi-Fi needs python3-gi. Install it using apt from SSH.') from None
        self.Gio, self.GLib = Gio, GLib
        self.deadline = time.monotonic() + 60
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except GLib.Error:
            raise WifiError('The system D-Bus is unavailable.') from None

    def v(self, signature, value):
        return self.GLib.Variant(signature, value)

    def call(self, path, interface, method, signature='', args=()):
        remaining = int((self.deadline - time.monotonic()) * 1000)
        if remaining <= 0:
            raise WifiError('Wi-Fi operation timed out. Refresh to check the current connection.')
        try:
            result = self.bus.call_sync(SERVICE, path, interface, method,
                self.v(signature, args) if signature else None, None,
                self.Gio.DBusCallFlags.NONE, min(5000, remaining), None)
            return result.unpack()
        except self.GLib.Error as error:
            # Never display a raw D-Bus error: a daemon error might quote settings/secrets.
            if any(word in str(error).lower() for word in ('permission', 'notauthorized', 'not authorized', 'denied')):
                raise WifiError('NetworkManager denied access. Check the radio user’s NetworkManager permissions from SSH.') from None
            raise WifiError('NetworkManager could not complete the request. Refresh status and check signal or credentials.') from None

    def props(self, path, interface):
        return self.call(path, PROPERTIES, 'GetAll', '(s)', (interface,))[0]


def ssid_bytes(value):
    try:
        raw = bytes(value)
    except (TypeError, ValueError):
        raise WifiError('Invalid network name returned by NetworkManager.') from None
    if not 0 < len(raw) <= 32:
        raise WifiError('Network name must contain 1–32 bytes.')
    return raw


def label(raw):
    try:
        text = raw.decode('utf-8')
        if any(ord(c) < 32 or ord(c) == 127 for c in text):
            raise ValueError()
        return text, True
    except (UnicodeError, ValueError):
        return 'Network with unsupported name encoding', False


def security(props):
    wpa, rsn = int(props.get('WpaFlags', 0)), int(props.get('RsnFlags', 0))
    flags = wpa | rsn
    if flags & 0x100:  # NM_802_11_AP_SEC_KEY_MGMT_PSK
        return 'wpa-psk', 'WPA2/WPA personal' + (' / WPA3' if flags & 0x400 else ''), True
    if flags & 0x400:  # SAE
        return 'sae', 'WPA3 personal', True
    if not props.get('Flags', 0) & 1 and flags == 0:
        return '', 'Open · unencrypted', True
    return 'unsupported', 'Enterprise / unsupported security', False


class WifiOperations:
    def __init__(self, bus, *, sleep=time.sleep, clock=time.monotonic, user=None):
        self.bus, self.sleep, self.clock = bus, sleep, clock
        self.user = user or pwd.getpwuid(os.getuid()).pw_name

    def devices(self):
        paths = self.bus.call(ROOT, SERVICE, 'GetDevices')[0]
        result = []
        for path in paths[:32]:
            props = self.bus.props(path, DEVICE)
            if props.get('DeviceType') == 2:
                name = props.get('Interface', '')
                if isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,15}', name):
                    result.append((name, path, props))
        return sorted(result, key=lambda item: (item[0] != 'wlan0', item[0]))

    def device(self, interface):
        devices = self.devices()
        if not devices:
            raise WifiError('No Wi-Fi adapter is available.')
        return next((row for row in devices if row[0] == interface), None) if interface else devices[0]

    def access_points(self, path):
        paths = self.bus.call(path, WIRELESS, 'GetAccessPoints')[0]
        active = self.bus.props(path, WIRELESS).get('ActiveAccessPoint', '/')
        selected = list(paths[:128])
        if active != '/' and active not in selected:
            selected.append(active)
        result = []
        for ap_path in selected:
            try:
                props = self.bus.props(ap_path, AP)
                raw = ssid_bytes(props.get('Ssid', []))
            except WifiError:
                continue  # Hidden/vanished access points are not actionable rows.
            name, valid = label(raw)
            mode, detail, supported = security(props)
            bssid = str(props.get('HwAddress', '')).upper()
            if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', bssid):
                continue
            supported = supported and valid and props.get('Mode') == 2
            result.append({'key': bssid, 'ssid': raw.hex(), 'name': name,
                'signal': max(0, min(100, int(props.get('Strength', 0)))),
                'security': detail, 'key_mgmt': mode, 'supported': supported,
                'active': ap_path == active, '_path': ap_path})
        return sorted(result, key=lambda row: (not row['active'], -row['signal'], row['name'], row['key']))

    def snapshot(self, interface='', *, rescan=False, message=''):
        manager = self.bus.props(ROOT, SERVICE)
        devices = self.devices()
        selected = next((row for row in devices if row[0] == interface), None) if interface else (devices[0] if devices else None)
        if interface and selected is None:
            selected = devices[0] if devices else None
            message = 'The previous Wi-Fi adapter disappeared; showing available adapters.'
        result = {'type': 'wifi', 'interfaces': [row[0] for row in devices],
            'interface': selected[0] if selected else '', 'items': [],
            'enabled': bool(manager.get('WirelessEnabled', False)),
            'hardware': bool(manager.get('WirelessHardwareEnabled', False)),
            'connected': False, 'network': '', 'address': '',
            'state': 'No Wi-Fi adapter', 'message': message,
            'internet': {0:'Internet access not checked', 1:'No Internet access',
                2:'Sign-in portal may be required', 3:'Limited Internet connectivity',
                4:'Internet connectivity reported'}.get(manager.get('Connectivity', 0), 'Internet status unknown')}
        if selected is None:
            return result
        name, path, device = selected
        hotspot = self.bus.props(path, WIRELESS).get('Mode') == 3
        if rescan and hotspot:
            result['message'] = 'This adapter is a hotspot; scanning and connection changes are disabled here.'
        if rescan and not hotspot and result['enabled'] and result['hardware']:
            try:
                old = self.bus.props(path, WIRELESS).get('LastScan', -1)
                self.bus.call(path, WIRELESS, 'RequestScan', '(a{sv})', ({},))
                until = self.clock() + 10
                while self.clock() < until:
                    self.sleep(.25)
                    if self.bus.props(path, WIRELESS).get('LastScan', -1) != old:
                        break
                else:
                    result['message'] = 'Scan is still pending; showing the latest available results.'
            except WifiError as error:
                result['message'] = str(error) + ' Showing cached networks.'
        rows = self.access_points(path) if not hotspot and result['enabled'] and result['hardware'] and device.get('State',0) >= 30 else []
        result['items'] = [{k:v for k,v in row.items() if not k.startswith('_')} for row in rows]
        device = self.bus.props(path, DEVICE)
        state = device.get('State', 0)
        result['state'] = ('Hotspot active · connection changes blocked' if hotspot else
            'Wi-Fi hardware is blocked' if not result['hardware'] else
            'Wi-Fi is disabled' if not result['enabled'] else
            {10:'Adapter unmanaged',20:'Adapter unavailable',30:'Not connected',40:'Preparing connection',
             50:'Connecting',60:'Authentication needed',70:'Obtaining IP address',80:'Checking connection',
             90:'Configuring connection',100:'Connected',110:'Disconnecting',120:'Connection failed'}.get(state,'Status unknown'))
        result['connected'] = state == 100
        result['network'] = next((row['name'] for row in rows if row['active']), '')
        ip_path = device.get('Ip4Config', '/')
        if ip_path != '/':
            addresses = self.bus.props(ip_path, SERVICE + '.IP4Config').get('AddressData', [])
            result['address'] = ', '.join(str(a.get('address', '')) for a in addresses[:4] if a.get('address'))
        return result

    def saved_profile(self, interface, raw, key_mgmt):
        paths = self.bus.call(ROOT + '/Settings', SERVICE + '.Settings', 'ListConnections')[0]
        for path in paths[:256]:
            settings = self.bus.call(path, PROFILE, 'GetSettings')[0]
            general = settings.get('connection', {})
            wifi = settings.get('802-11-wireless', {})
            if (general.get('type') == '802-11-wireless'
                and general.get('interface-name') in (None, '', interface)
                and bytes(wifi.get('ssid', [])) == raw
                and wifi.get('mode', 'infrastructure') == 'infrastructure'
                and settings.get('802-11-wireless-security', {}).get('key-mgmt', '') == key_mgmt):
                return path
        return None

    def settings(self, interface, raw, key_mgmt, password):
        v = self.bus.v
        name, _ = label(raw)
        settings = {'connection': {'id':v('s','La Calma · ' + name),
            'uuid':v('s',str(uuid.uuid4())), 'type':v('s','802-11-wireless'),
            'interface-name':v('s',interface), 'autoconnect':v('b',False),
            'permissions':v('as',['user:' + self.user + ':'])},
            '802-11-wireless': {'ssid':v('ay',raw), 'mode':v('s','infrastructure')},
            'ipv4': {'method':v('s','auto')}, 'ipv6': {'method':v('s','auto')}}
        if key_mgmt:
            settings['802-11-wireless-security'] = {'key-mgmt':v('s',key_mgmt),
                'psk':v('s',password), 'psk-flags':v('u',0)}
        return settings

    def connect(self, request):
        interface, bssid = request.get('interface'), request.get('key')
        password = request.get('password', '')
        if not isinstance(interface,str) or not isinstance(bssid,str) or not isinstance(password,str):
            raise WifiError('Invalid Wi-Fi connection request.')
        if len(password.encode('utf-8')) > 64 or any(c in password for c in ('\0','\r','\n')):
            raise WifiError('Invalid Wi-Fi password length or characters.')
        selected = self.device(interface)
        if selected is None:
            raise WifiError('The selected Wi-Fi adapter disappeared.')
        interface, path, device = selected
        wireless = self.bus.props(path, WIRELESS)
        if wireless.get('Mode') == 3:
            raise WifiError('This adapter is running a hotspot. Its configuration was left unchanged.')
        row = next((row for row in self.access_points(path) if row['key'] == bssid), None)
        if row is None or row['ssid'] != request.get('ssid'):
            raise WifiError('The selected network changed or disappeared. Refresh and select it again.')
        if not row['supported']:
            raise WifiError('This security type or network name is not supported by this pane.')
        if row['active'] and device.get('State') == 100:
            return self.snapshot(interface, message='Already connected to this network.')
        raw, key_mgmt = bytes.fromhex(row['ssid']), row['key_mgmt']
        if not key_mgmt and password:
            raise WifiError('This is an open network; clear the password field before connecting.')
        profile = self.saved_profile(interface, raw, key_mgmt) if not password else None
        if not profile and key_mgmt:
            size = len(password.encode('utf-8'))
            valid = (1 <= size <= 63) if key_mgmt == 'sae' else (8 <= size <= 63 or (size == 64 and bool(re.fullmatch('[0-9a-fA-F]{64}',password))))
            if not valid:
                raise WifiError('Enter the Wi-Fi password, or leave it blank only when a saved connection exists.')
        created = None
        try:
            if profile:
                active = self.bus.call(ROOT, SERVICE, 'ActivateConnection', '(ooo)', (profile,path,row['_path']))[0]
            else:
                settings = self.settings(interface,raw,key_mgmt,password)
                created, active, _ = self.bus.call(ROOT,SERVICE,'AddAndActivateConnection2',
                    '(a{sa{sv}}ooa{sv})',(settings,path,row['_path'],{'persist':self.bus.v('s','memory')}))
            until = self.clock() + 35
            while self.clock() < until:
                current = self.bus.props(active, ACTIVE)
                state = current.get('State', 0)
                if state == 2:  # NM_ACTIVE_CONNECTION_STATE_ACTIVATED
                    break
                if state == 4:
                    raise WifiError('Connection failed. Check the password and signal, then refresh status.')
                self.sleep(.25)
            else:
                raise WifiError('Connection timed out. Refresh to check the current network.')
        except WifiError:
            if created:
                try: self.bus.call(created,PROFILE,'Delete')
                except WifiError: pass
            raise
        message = 'Connected using the saved NetworkManager profile.'
        if created:
            try:
                settings['connection']['autoconnect'] = self.bus.v('b',True)
                self.bus.call(created,PROFILE,'UpdateUnsaved','(a{sa{sv}})',(settings,))
                self.bus.call(created,PROFILE,'Save')
                message = 'Connected. NetworkManager saved this connection for automatic reconnection.'
            except WifiError:
                message = 'Connected, but the new profile could not be saved. Reconnect after restarting if needed.'
        return self.snapshot(interface,message=message)

    def run(self, request):
        if not isinstance(request,dict) or request.get('action') not in ('status','scan','connect','enable'):
            raise WifiError('Invalid Wi-Fi action.')
        interface = request.get('interface','')
        if not isinstance(interface,str) or (interface and not re.fullmatch(r'[A-Za-z0-9_.-]{1,15}',interface)):
            raise WifiError('Invalid Wi-Fi adapter.')
        if request['action'] == 'connect':
            return self.connect(request)
        if request['action'] == 'enable':
            self.bus.call(ROOT,PROPERTIES,'Set','(ssv)',(SERVICE,'WirelessEnabled',self.bus.v('b',True)))
        return self.snapshot(interface,rescan=request['action']=='scan')


def main():
    try:
        data = sys.stdin.buffer.read(8193)
        if len(data)>8192:
            raise WifiError('Oversized Wi-Fi request.')
        try: request=json.loads(data)
        except (ValueError,UnicodeError): raise WifiError('Invalid Wi-Fi request.') from None
        if not isinstance(request,dict) or request.get('action') not in ('status','scan','connect','enable'):
            raise WifiError('Invalid Wi-Fi action.')
        result=WifiOperations(GioBus()).run(request)
        print(json.dumps(result,ensure_ascii=False),flush=True)
        return 0
    except WifiError as error:
        print(json.dumps({'type':'error','message':str(error)},ensure_ascii=False),flush=True)
        return 1
    except Exception:
        # No traceback or settings dump: the request can contain a password.
        print(json.dumps({'type':'error','message':'Wi-Fi operation failed. Refresh status; the connection may have changed.'}),flush=True)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
