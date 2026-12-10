"""Maintainer build. End users download the resulting portable ZIP instead."""
import hashlib
import importlib.metadata as meta
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'OneClickAudioSync'
ARTIFACT = 'OneClick-Audio-Sync-v121-Windows-x64.zip'


def main():
    if sys.platform != 'win32' or struct.calcsize('P') != 8 or os.environ.get('PROCESSOR_ARCHITECTURE', '').upper() != 'AMD64':
        raise SystemExit('Build with x64 Windows Python on an x64 Windows machine or runner.')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
                    '--windowed', '--noupx', '--name', NAME, '--icon', 'assets/icon.ico',
                    '--add-data', 'assets:assets', '--paths', 'delay-calibration',
                    '--paths', 'bluetooth-reconnect', '--collect-binaries', '_sounddevice_data',
                    '--collect-data', '_sounddevice_data', '--hidden-import', '_sounddevice',
                    'portable_entry.py'], cwd=ROOT, check=True)
    folder = ROOT / 'dist' / NAME
    exe = folder / (NAME + '.exe')
    with tempfile.TemporaryDirectory() as d:
        result = Path(d) / 'smoke.txt'
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith('PYTHON')}
        # Exclude the build interpreter and any system Python from PATH for the smoke test.
        windows = Path(os.environ['SYSTEMROOT'])
        env = {k:v for k,v in env.items() if k.upper() != 'PATH'}
        env['PATH'] = os.pathsep.join(str(p) for p in (windows/'System32', windows))
        run = subprocess.run([str(exe),'--build-smoke',str(result)],cwd=d,env=env,timeout=45)
        message = result.read_text(encoding='utf8') if result.is_file() else 'No smoke-test result.'
        if run.returncode or message != 'OK':
            raise SystemExit(f'Portable smoke test failed ({run.returncode}): {message}')
    for name, flag in [('Try Demo','--demo'),('Reconnect saved device','--reconnect'),
                       ('Reconnect and restart engine','--combined'),('Open delay calibration','--delay'),('Apply saved delay','--delay --apply')]:
        (folder/(name+'.cmd')).write_bytes(f'@echo off\r\nstart "" "%~dp0{NAME}.exe" {flag}\r\n'.encode('ascii'))
    shutil.copy2(ROOT/'docs'/'portable-quick-start.txt',folder/'START HERE.txt')
    notices = folder/'Third-party-notices'
    notices.mkdir(exist_ok=True)
    python_license = Path(sys.base_prefix)/'LICENSE.txt'
    if not python_license.is_file():
        raise SystemExit('Python LICENSE.txt missing from build interpreter.')
    shutil.copy2(python_license,notices/'Python-LICENSE.txt')
    for name in ('pyinstaller','sounddevice','cffi','pycparser'):
        dist = meta.distribution(name)
        for entry in dist.files or ():
            if '.dist-info/' in str(entry) and any(x in entry.name.lower() for x in ('license','copying','notice')):
                shutil.copy2(entry.locate(),notices/f'{name}-{entry.name}')
    archive = ROOT/'dist'/ARTIFACT
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob('*')):
            if path.is_file(): z.write(path,path.relative_to(folder.parent))
    with archive.open('rb') as f: digest = hashlib.file_digest(f,'sha256').hexdigest()
    archive.with_suffix('.zip.sha256').write_text(f'{digest}  {archive.name}\n',encoding='ascii')
    print(archive)


if __name__ == '__main__': main()
