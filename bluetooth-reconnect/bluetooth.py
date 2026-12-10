import ctypes as c
import sys, subprocess, time, re
from dataclasses import dataclass
from uuid import UUID

D=c.c_uint32; H=c.c_void_p; P=c.POINTER; B=c.c_int32
class Search(c.Structure):
    _fields_=[('size',D),('auth',B),('remembered',B),('unknown',B),('connected',B),
              ('inquiry',B),('timeout',c.c_ubyte),('radio',H)]
class Info(c.Structure):
    _fields_=[('size',D),('address',c.c_uint64),('device_class',D),('connected',B),
              ('remembered',B),('authenticated',B),('last_seen',c.c_uint16*8),
              ('last_used',c.c_uint16*8),('name',c.c_uint16*248)]
class Guid(c.Structure):
    _fields_=[('data1',D),('data2',c.c_uint16),('data3',c.c_uint16),('data4',c.c_ubyte*8)]
SINK=UUID('0000110b-0000-1000-8000-00805f9b34fb').bytes_le

@dataclass(frozen=True)
class Device:
    address:int
    name:str
    connected:bool
    paired:bool
    sink:bool
    @property
    def mac(self): return ':'.join(f'{b:02X}' for b in self.address.to_bytes(6,'big'))

def helper_args(action, device):
    verb = {'disconnect': 'disconnect-bluetooth-audio-device-by-mac',
            'connect': 'pair-by-mac'}[action]
    return [verb, '--mac', device.mac, '--type', 'Bluetooth']


def signed_exit(code):
    return c.c_int32(code).value


class HelperError(RuntimeError):
    def __init__(self, action, code, output):
        self.code = signed_exit(code)
        self.parser_error = bool(re.search(r"Required option ['\"]type['\"] is missing", output, re.I))
        detail = ' It rejected the arguments; no request was sent.' if self.parser_error else ''
        super().__init__(f'{action.title()} helper returned exit code {self.code}.{detail}')


class WindowsBluetooth:
    def __init__(self, capture=lambda _: None):
        self.capture = capture
        if sys.platform!='win32' or c.sizeof(H)!=8:
            raise RuntimeError('This preview requires 64-bit Python on Windows.')
        if c.sizeof(Search)!=40 or c.sizeof(Info)!=560 or c.sizeof(Guid)!=16:
            raise RuntimeError('Unexpected Windows Bluetooth structure layout.')
        dll=c.WinDLL('bthprops.cpl',use_last_error=True)
        def bind(n,restype,*args):
            f=getattr(dll,n); f.restype=restype; f.argtypes=args; return f
        self.first=bind('BluetoothFindFirstDevice',H,P(Search),P(Info))
        self.next=bind('BluetoothFindNextDevice',B,H,P(Info))
        self.close=bind('BluetoothFindDeviceClose',B,H)
        self.services=bind('BluetoothEnumerateInstalledServices',D,H,P(Info),P(D),P(Guid))

    def devices(self):
        s=Search(c.sizeof(Search),1,1,0,1,0,0,None)
        info=Info(); info.size=c.sizeof(info)
        c.set_last_error(0)
        handle=self.first(c.byref(s),c.byref(info))
        if not handle:
            code=c.get_last_error()
            if code==259: return []
            raise OSError(f'Bluetooth enumeration failed (Windows error {code}). Check Bluetooth is on.')
        result={}
        try:
            while True:
                count=D(64); services=(Guid*64)()
                rc=self.services(None,c.byref(info),c.byref(count),services)
                sink=rc in (0,234) and any(bytes(g)==SINK for g in services[:min(count.value,64)])
                address=info.address & ((1<<48)-1)
                if address:
                    raw=bytes(info.name).decode('utf-16-le',errors='replace').split('\0',1)[0]
                    dev=Device(address,raw or 'Unnamed audio device',bool(info.connected),bool(info.authenticated),sink)
                    if address not in result or dev.connected: result[address]=dev
                info=Info(); info.size=c.sizeof(info)
                c.set_last_error(0)
                if not self.next(handle,c.byref(info)):
                    err=c.get_last_error()
                    if err!=259: raise OSError(f'Bluetooth enumeration stopped (Windows error {err}).')
                    break
        finally:
            self.close(handle)
        return list(result.values())

    def command(self, helper, action, dev):
        args=helper_args(action, dev)
        frozen = getattr(sys, 'frozen', False)
        if frozen:
            dll = c.WinDLL('kernel32', use_last_error=True)
            set_directory = dll.SetDllDirectoryW
            set_directory.argtypes = [c.c_wchar_p]
            set_directory.restype = B
            if not set_directory(None):
                raise c.WinError(c.get_last_error())
        try:
            cp=subprocess.run([str(helper),*args],cwd=helper.parent,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20,creationflags=0x08000000)
        finally:
            if frozen:
                set_directory(str(sys._MEIPASS))
        output = b'\n'.join((cp.stdout or b'', cp.stderr or b'')).decode('utf-8', errors='replace').strip()
        self.capture((f'{action.title()} | exit code {signed_exit(cp.returncode)}\n' + output)[:4000])
        if cp.returncode:
            raise HelperError(action, cp.returncode, output)


def candidates(devices):
    return sorted((d for d in devices if d.paired and d.sink),
                  key=lambda d:(not d.connected,d.name.casefold(),d.address))


def cycle(backend, helper, address, reconnect_only=False, status=lambda _:None,
          timeout=8, clock=time.monotonic, sleep=time.sleep):
    def request(action, device):
        try:
            backend.command(helper, action, device)
        except HelperError as exc:
            status(str(exc))
            if exc.parser_error:
                raise
        except subprocess.TimeoutExpired:
            status(f'{action.title()} helper timed out; checking device state.')
        except (RuntimeError, OSError) as exc:
            status(f'{action.title()} helper request failed ({type(exc).__name__}); checking device state.')
        else:
            status(f'{action.title()} helper returned 0; checking device state.')

    def get(): return next((d for d in backend.devices() if d.address==address),None)
    def wait(connected):
        end=clock()+timeout
        while True:
            d=get()
            if d and d.paired and d.connected==connected: return d
            if clock()>=end: return None
            sleep(.25)
    dev=get()
    if not dev or not dev.paired or not dev.sink:
        raise RuntimeError('Selected device is not listed as an already paired classic stereo audio device.')
    if reconnect_only and dev.connected:
        return 'Windows already reports this device connected. Check playback.'
    if not reconnect_only and not dev.connected:
        raise RuntimeError('Device is no longer connected. Use Reconnect only.')
    if not reconnect_only:
        status('Disconnecting the selected device...')
        request('disconnect',dev)
        status('Waiting for Windows to report disconnected...')
        dev=wait(False)
        if not dev:
            raise RuntimeError('Disconnection not confirmed. No connect command sent. Check Bluetooth settings.')
    # Never send a pairing command for an address that Windows now reports unpaired.
    dev=get()
    if not dev or not dev.paired:
        raise RuntimeError('Pairing could not be confirmed; no connect command sent.')
    if not dev.connected:
        status('Reconnecting the selected device without removing its pairing...')
        request('connect',dev)
    if not wait(True):
        raise RuntimeError('Reconnection not confirmed. Use Reconnect only or connect in Bluetooth settings.')
    return 'Bluetooth link reconnected. Check the audio output and timing in your player.'


class Demo:
    def __init__(self): self.connected=True
    def devices(self):
        return [Device(1,'Demo stereo speakers',self.connected,True,True),Device(2,'Demo headphones',False,True,True)]
    def command(self,helper,action,dev):
        time.sleep(.35)
        if dev.address==1:self.connected=action=='connect'
        else:raise RuntimeError('Demo headphones are not available.')

