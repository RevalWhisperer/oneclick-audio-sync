"""OneClick Audio Sync desktop interface."""
import os
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
from audio_engine import Engine
from sync_core import LIMIT, Profile

class Window:
    def __init__(self, root, sd, apply):
        self.root, self.engine = root, Engine(sd)
        self.path = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'OneClickAudioSync' / 'profile.json'
        self.saved = None
        self.restart = None
        self.started = 0
        root.title('OneClick Audio Sync')
        root.minsize(624, 515)
        root.protocol('WM_DELETE_WINDOW', self.close)
        frame = ttk.Frame(root, padding=18)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text='OneClick Audio Sync', font=('Segoe UI', 16, 'bold')).grid(row=0, columnspan=2, sticky='w')
        ttk.Label(frame, text='Select your virtual cable recording device, not a microphone.\nTurn both speaker volumes down before testing.').grid(row=1, columnspan=2, sticky='w', pady=(4, 12))
        self.fields = []
        for row, label in enumerate(('Cable recording source', 'Cable playback side', 'Output A', 'Output B'), 2):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky='w', padx=(0, 12))
            box = ttk.Combobox(frame, state='readonly', width=42)
            box.grid(row=row, column=1, sticky='ew', pady=3)
            box.bind('<<ComboboxSelected>>', lambda _: self.stop())
            self.fields.append(box)
        tools = ttk.Frame(frame)
        tools.grid(row=6, columnspan=2, sticky='w', pady=9)
        for text, action in [('Test A', lambda: self.play('a')), ('Test B', lambda: self.play('b')),
                             ('Check sync', lambda: self.play('test')), ('Stop', self.stop)]:
            ttk.Button(tools, text=text, command=action).pack(side='left', padx=(0, 6))
        ttk.Label(frame, text='Which click arrives first? Add delay to that output.').grid(row=7, columnspan=2, sticky='w')
        adjust = ttk.Frame(frame)
        adjust.grid(row=8, columnspan=2, sticky='w', pady=5)
        for text, delta in [('A +10 ms', 10), ('A +1 ms', 1), ('Reset', None), ('B +1 ms', -1), ('B +10 ms', -10)]:
            ttk.Button(adjust, text=text, command=lambda v=delta: self.nudge(v)).pack(side='left', padx=(0, 5))
        self.offset = 0
        self.delay_label = tk.StringVar()
        ttk.Label(frame, textvariable=self.delay_label).grid(row=9, columnspan=2, sticky='w')
        self.show_delay()
        actions = ttk.Frame(frame)
        actions.grid(row=10, columnspan=2, sticky='w', pady=10)
        for text, action in [('Play music (preview)', lambda: self.play('music')), ('Save profile', self.save), ('Apply saved sync', self.apply)]:
            ttk.Button(actions, text=text, command=action).pack(side='left', padx=(0, 6))
        self.status = tk.StringVar(value='Ready. Test A and B individually before checking sync.')
        self.health = tk.StringVar()
        ttk.Label(frame, textvariable=self.status, wraplength=550, justify='left').grid(row=11, columnspan=2, sticky='w', pady=4)
        ttk.Label(frame, textvariable=self.health, wraplength=550).grid(row=12, columnspan=2, sticky='w')
        ttk.Label(frame, text='Device list stale after reconnect? Close this window and reopen it.', wraplength=550).grid(row=13, columnspan=2, sticky='w', pady=(8, 0))
        try:
            devices = self.engine.devices()
            for box, direction in zip(self.fields, ['max_input_channels'] + ['max_output_channels'] * 3):
                box['values'] = sorted({d['name'] for _, d in devices if d[direction] >= 2}, key=str.casefold)
            if self.path.exists():
                self.saved = Profile.load(self.path)
                self.populate(self.saved)
        except Exception as exc:
            self.status.set(f'Setup: {exc}')
        if apply:
            root.after(100, self.apply)
        root.after(800, self.poll)

    def show_delay(self):
        s = self.offset
        self.delay_label.set(f'Added delay: Output {"A" if s > 0 else "B"} by {abs(s)} ms' if s else 'Added delay: none')

    def populate(self, p):
        for box, val in zip(self.fields, (p.source, p.cable_playback, p.a, p.b)):
            box.set(val)
        self.offset = p.offset_ms
        self.show_delay()

    def chosen(self):
        return Profile(*(b.get() for b in self.fields), self.offset).validate()

    def play(self, mode, profile=None, applied=False):
        self.cancel_restart()
        try:
            self.engine.start(profile or self.chosen(), mode)
            self.started = time.monotonic()
            if mode == 'music':
                text = 'Profile applied. Listen to verify sync.' if applied else 'Music preview active. Play audio into the virtual cable.'
            else:
                text = 'Quiet click test active. Use Stop to end the test.'
            self.status.set(text)
        except Exception as exc:
            kept = ' Previous stream left running.' if self.engine.streams else ''
            self.status.set(f'Could not start: {exc}.{kept}')

    def cancel_restart(self):
        if self.restart is not None:
            self.root.after_cancel(self.restart)
            self.restart = None

    def stop(self):
        self.cancel_restart()
        self.engine.stop()
        self.health.set('')
        self.status.set('Stopped. Windows routing was not changed.')

    def nudge(self, delta):
        self.offset = 0 if delta is None else max(-LIMIT, min(LIMIT, self.offset + delta))
        self.show_delay()
        self.cancel_restart()
        if self.engine.mode == 'test':
            self.restart = self.root.after(260, self.restart_test)
        elif self.engine.mode == 'music':
            self.status.set('Delay edited. Use Play music (preview) to hear it, then save if satisfied.')

    def restart_test(self):
        self.restart = None
        self.play('test')

    def save(self):
        try:
            p = self.chosen()
            # Refuse profiles whose current endpoint names cannot be resolved uniquely.
            from sync_core import find_unique
            devices = self.engine.devices()
            for name, direction in [(p.source, 'max_input_channels')] + [(name, 'max_output_channels') for name in (p.cable_playback, p.a, p.b)]:
                find_unique(devices, name, direction)
            p.save(self.path)
            self.saved = p
            self.status.set('Profile saved locally. Apply saved sync or use the launcher.')
        except Exception as exc:
            self.status.set(f'Could not save: {exc}')

    def apply(self):
        if not self.saved:
            self.status.set('No saved profile. Select your devices, calibrate, then save.')
            return
        self.populate(self.saved)
        self.play('music', self.saved, applied=True)

    def poll(self):
        try:
            info = self.engine.health()
            if info and not self.engine.blocks and time.monotonic() - self.started > 3:
                info += ' | No source blocks yet. Check your virtual cable.'
            self.health.set(info)
        except Exception as exc:
            self.stop()
            self.status.set(str(exc))
        self.root.after(800, self.poll)

    def close(self):
        self.stop()
        self.root.destroy()


def main():
    if sys.platform != 'win32':
        raise SystemExit('OneClick Audio Sync requires Windows.')
    import ctypes
    from ctypes import wintypes
    root = tk.Tk()
    root.withdraw()
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateMutexW(None, False, r'Local\OneClickAudioSync-9c621f51')
    error = ctypes.get_last_error()
    if not handle:
        messagebox.showerror('OneClick Audio Sync', 'Could not reserve a single audio session.')
        root.destroy()
        return
    try:
        if error == 183:
            messagebox.showinfo('OneClick Audio Sync', 'Already open. Use Apply saved sync in that window.')
            root.destroy()
            return
        try:
            import sounddevice as sd
        except (ImportError, OSError) as exc:
            messagebox.showerror('OneClick Audio Sync', f'Run Setup.cmd first. {exc}')
            root.destroy()
            return
        Window(root, sd, '--apply' in sys.argv[1:])
        root.deiconify()
        root.mainloop()
    finally:
        kernel.CloseHandle(handle)

if __name__ == '__main__':
    main()
