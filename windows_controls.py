"""Installed Voicemeeter API and Windows desktop shortcuts."""
from contextlib import contextmanager
import ctypes as c
import os
from pathlib import Path
import subprocess
import sys
import time


def voicemeeter_dll():
    name = 'VoicemeeterRemote64.dll' if c.sizeof(c.c_void_p) == 8 else 'VoicemeeterRemote.dll'
    folders = []
    import winreg
    key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\VB:Voicemeeter {17359A74-1236-5467}'
    for flag in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key,0,winreg.KEY_READ|flag) as k:
                for field in ('InstallLocation','UninstallString'):
                    try:
                        raw = os.path.expandvars(winreg.QueryValueEx(k,field)[0]).strip()
                        if field=='InstallLocation': folders.append(Path(raw.strip('"')))
                        else:
                            exe=raw[1:].split('"',1)[0] if raw.startswith('"') else raw.lower().split('.exe',1)[0]+'.exe'
                            folders.append(Path(exe).parent)
                    except (OSError,TypeError,AttributeError): pass
        except OSError: pass
    for field in ('ProgramFiles(x86)','ProgramW6432','ProgramFiles'):
        if os.environ.get(field): folders.append(Path(os.environ[field])/'VB'/'Voicemeeter')
    for path in folders:
        if path.is_absolute() and (path/name).is_file(): return path/name
    raise RuntimeError('Installed Voicemeeter Remote DLL not found. Check the Voicemeeter installation.')


def remote_api():
    if sys.platform!='win32': raise RuntimeError('Voicemeeter restart requires Windows.')
    api=c.WinDLL(str(voicemeeter_dll()))
    for name,args in [('Login',[]),('Logout',[]),('IsParametersDirty',[]),('SetParameterFloat',[c.c_char_p,c.c_float]),('GetParameterFloat',[c.c_char_p,c.POINTER(c.c_float)])]:
        f=getattr(api,'VBVMR_'+name);f.argtypes=args;f.restype=c.c_int32
    return api


@contextmanager
def voicemeeter_session(api=None, sleep=time.sleep):
    api=remote_api() if api is None else api
    rc=api.VBVMR_Login()
    try:
        if rc==1: raise RuntimeError('Open Voicemeeter first. The app will not start it automatically.')
        if rc!=0: raise RuntimeError(f'Voicemeeter Remote login failed ({rc}).')
        for _ in range(20):
            if api.VBVMR_IsParametersDirty()>=0: break
            sleep(.05)
        else: raise RuntimeError('Voicemeeter is not responding to its Remote API.')
        yield api
    finally:
        if rc in (0,1): api.VBVMR_Logout()


def restart_engine(api, sleep=time.sleep, status=lambda _:None):
    code=api.VBVMR_SetParameterFloat(b'Command.Restart',1.0)
    if code!=0: raise RuntimeError(f'Voicemeeter rejected the restart request ({code}).')
    status('Voicemeeter returned 0; keeping the Remote session open briefly.')
    # The API provides no restart completion acknowledgement. Give the
    # command time to be processed before closing the Remote client.
    for _ in range(25):
        sleep(.04)
        api.VBVMR_IsParametersDirty()


def voicemeeter_request(api=None, sleep=time.sleep, status=lambda _:None):
    with voicemeeter_session(api, sleep) as client:
        restart_engine(client, sleep, status)


def combined(reconnect, status, api=None, sleep=time.sleep, before_restart=lambda:None):
    with voicemeeter_session(api,sleep) as client:
        result=reconnect()
        status('Bluetooth link connected; allowing the audio endpoint a moment to return...')
        sleep(1.0)  # A grace period, not endpoint verification.
        before_restart()
        try: restart_engine(client, sleep, status)
        except Exception as exc: raise RuntimeError(f'{result} Voicemeeter restart failed: {exc}') from exc
    return 'Bluetooth link connected. Voicemeeter restart requested. Check playback.'


def delay_backup_path(bus):
    delay_flag(bus)
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'OneClickAudioSync'/f'delay-A{bus}.json'


def valid_delay(value):
    if type(value) not in (int,float) or not 0 < value <= 500:
        raise ValueError('Restore delay must be greater than 0 and at most 500 ms.')
    return float(value)


def save_delay(bus, value, path=None):
    import json, tempfile
    delay_flag(bus)
    value=valid_delay(value)
    path=delay_backup_path(bus) if path is None else path
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False) as f:
            temp=Path(f.name)
            json.dump({'bus':bus,'ms':value},f)
        temp.replace(path)
    finally:
        if temp is not None: temp.unlink(missing_ok=True)


def change_delay(bus, restore=False, api=None, sleep=time.sleep, path=None):
    import json
    delay_flag(bus)
    path=delay_backup_path(bus) if path is None else path
    if restore:
        if not path.is_file():
            raise RuntimeError(f'No restore value for A{bus}. Use Set Restore Value if it was already zero.')
        record=json.loads(path.read_text(encoding='utf8'))
        if not isinstance(record,dict) or record.get('bus')!=bus:
            raise RuntimeError(f'Invalid restore record for A{bus}; nothing changed.')
        target=valid_delay(record.get('ms'))
    else:
        target=0.0
    parameter=f'Option.delay[{bus-1}]'.encode('ascii')
    with voicemeeter_session(api,sleep) as client:
        value=c.c_float()
        code=client.VBVMR_GetParameterFloat(parameter,c.byref(value))
        if code!=0: raise RuntimeError(f'Cannot read A{bus} output delay ({code}); nothing was changed.')
        previous=value.value
        eps=0.0001
        if abs(previous-target)<=eps:
            return f'A{bus} output delay is already {target:g} ms.'
        if not restore:
            # Persist first. If the disk write fails, the live setting is left alone.
            save_delay(bus,previous,path)
        elif previous!=0:
            raise RuntimeError(f'A{bus} already has a different nonzero delay ({previous:g} ms). Left unchanged.')
        code=client.VBVMR_SetParameterFloat(parameter,target)
        if code!=0: raise RuntimeError(f'Voicemeeter rejected the A{bus} delay write ({code}).')
        for _ in range(25):
            sleep(.04)
            client.VBVMR_IsParametersDirty()
            if client.VBVMR_GetParameterFloat(parameter,c.byref(value))==0 and abs(value.value-target)<=eps:
                suffix=f' Saved {previous:g} ms for Restore Delay.' if not restore else ''
                return f'Voicemeeter reports A{bus} output delay at {target:g} ms.'+suffix
        raise RuntimeError(f'Delay request sent, but A{bus} did not read back as {target:g} ms. Check Voicemeeter System Settings.')


def remove_delay(bus, api=None, sleep=time.sleep, path=None):
    return change_delay(bus,False,api,sleep,path)


def restore_delay(bus, api=None, sleep=time.sleep, path=None):
    return change_delay(bus,True,api,sleep,path)


def delay_flag(bus, restore=False):
    if type(bus) is not int or bus not in range(1,6):
        raise ValueError('Choose an output from A1 to A5.')
    return f'--{"restore" if restore else "remove"}-delay=A{bus}'


def shortcut_command(root, frozen, executable, flag='--combined'):
    exe = Path(executable)
    if frozen: return str(exe), flag, str(exe.parent), str(exe)+',0'
    windowed=exe.with_name('pythonw.exe')
    if windowed.is_file(): exe=windowed
    return str(exe), subprocess.list2cmdline([str(root/'dashboard.py'),flag]), str(root), str(root/'assets'/'icon.ico')+',0'


def desktop_shortcut(root, bus=None, *, prepare=None, restore=False):
    if sys.platform!='win32': raise RuntimeError('Desktop shortcuts require Windows.')
    flag='--combined' if bus is None else delay_flag(bus,restore)
    filename='OneClick Audio Sync - Bluetooth and Voicemeeter.lnk' if bus is None else f'OneClick Audio Sync - {"Restore" if restore else "Remove"} A{bus} delay.lnk'
    target,args,work,icon=shortcut_command(root,getattr(sys,'frozen',False),sys.executable,flag)
    env=dict(os.environ)
    env.update(OCAS_TARGET=target, OCAS_ARGS=args, OCAS_WORK=work, OCAS_ICON=icon, OCAS_LINK=filename)
    script = r"""
$ErrorActionPreference = 'Stop'
$wsh = New-Object -ComObject WScript.Shell
$desktop = $wsh.SpecialFolders.Item('Desktop')
if (-not $desktop -or -not (Test-Path -LiteralPath $desktop -PathType Container)) { throw 'Desktop folder unavailable.' }
$p = Join-Path $desktop $env:OCAS_LINK
if ((Test-Path -LiteralPath $p) -and -not (Test-Path -LiteralPath $p -PathType Leaf)) { throw 'Shortcut path is not a file.' }
$link = $wsh.CreateShortcut($p)
$link.TargetPath = $env:OCAS_TARGET
$link.Arguments = $env:OCAS_ARGS
$link.WorkingDirectory = $env:OCAS_WORK
$link.IconLocation = $env:OCAS_ICON
$link.Description = 'OneClick Audio Sync by RevalWhisperer'
$link.Save()
if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw 'Shortcut was not created.' }
"""
    ps = Path(os.environ['SYSTEMROOT'])/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    if prepare is not None: prepare()
    result=subprocess.run([str(ps),'-NoProfile','-NonInteractive','-Command',script],
                          env=env,capture_output=True,timeout=15,creationflags=0x08000000)
    if result.returncode:
        text=(result.stderr or result.stdout).decode(errors='replace').strip()
        raise RuntimeError(text.splitlines()[0] if text else f'Shortcut failed ({result.returncode}).')
