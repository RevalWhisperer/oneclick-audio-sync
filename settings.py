import json, hashlib, os, tempfile
from dataclasses import dataclass, asdict
from pathlib import Path

@dataclass(frozen=True)
class Settings:
    address: int | None = None
    helper: str = ''
    digest: str = ''
    apply_audio: bool = False

    def validate(self):
        if self.address is not None and (type(self.address) is not int or not 0 < self.address < 2**48):
            raise ValueError('Invalid saved device.')
        if type(self.apply_audio) is not bool or not isinstance(self.helper,str) or not isinstance(self.digest,str):
            raise ValueError('Invalid settings.')
        if bool(self.helper)!=bool(self.digest) or (self.digest and (len(self.digest)!=64 or any(c not in '0123456789abcdef' for c in self.digest))):
            raise ValueError('Invalid helper fingerprint.')
        return self

    @classmethod
    def load(cls,path):
        return cls(**json.loads(path.read_text(encoding='utf8'))).validate() if path.exists() else cls()

    def save(self,path):
        self.validate(); path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False) as f:
            t=Path(f.name)
            try: json.dump(asdict(self),f,indent=2)
            except Exception:
                f.close();t.unlink(missing_ok=True);raise
        try: t.replace(path)
        finally: t.unlink(missing_ok=True)

def fingerprint(path):
    if not path.is_absolute() or path.name.lower()!='bluetoothdevicepairing.exe' or not path.is_file():
        raise ValueError('Choose BluetoothDevicePairing.exe from the upstream release.')
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def verify_helper(settings):
    path=Path(settings.helper)
    if not settings.helper or fingerprint(path)!=settings.digest:
        raise ValueError('Choose the reconnect helper again. It is missing or its contents changed.')
    return path
