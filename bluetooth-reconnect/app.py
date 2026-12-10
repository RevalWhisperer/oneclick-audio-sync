import os, sys, threading, queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from bluetooth import WindowsBluetooth, candidates, cycle


def main():
    root=tk.Tk(); root.title('OneClick Audio Sync | Bluetooth'); root.minsize(580,310)
    frame=ttk.Frame(root,padding=16); frame.pack(fill='both',expand=True); frame.columnconfigure(0,weight=1)
    ttk.Label(frame,text='Bluetooth audio reconnect',font=('Segoe UI',16,'bold')).grid(sticky='w')
    ttk.Label(frame,text='Select an already paired audio device. Connected devices appear first.').grid(sticky='w',pady=6)
    picker=ttk.Combobox(frame,state='readonly'); picker.grid(sticky='ew',pady=4)
    path=tk.StringVar(value='No reconnect helper selected.')
    ttk.Label(frame,textvariable=path,wraplength=540).grid(sticky='w',pady=4)
    msg=tk.StringVar(value='Ready.')
    ttk.Label(frame,textvariable=msg,wraplength=540,justify='left').grid(sticky='w',pady=10)
    rack=ttk.Frame(frame); rack.grid(sticky='w')
    devices=[]; helper=None; busy=False; events=queue.Queue()
    def controls():
        d=selected()
        picker.configure(state='disabled' if busy else 'readonly')
        for key,ok in [('Refresh',True),('Choose helper',True),('Reconnect for sync',bool(d and d.connected and helper)),('Reconnect only',bool(d and not d.connected and helper))]:
            buttons[key].configure(state='normal' if ok and not busy else 'disabled')
    def selected():
        i=picker.current(); return devices[i] if 0<=i<len(devices) else None
    def choose():
        nonlocal helper
        val=filedialog.askopenfilename(title='Select BluetoothDevicePairing.exe',filetypes=[('Executable','*.exe')])
        if val:
            p=Path(val).resolve()
            if p.name.lower()!='bluetoothdevicepairing.exe':
                msg.set('Select BluetoothDevicePairing.exe from the upstream project release.');return
            helper=p; path.set('Helper selected for this session.'); controls()
    def task(operation=None):
        nonlocal busy
        if busy:return
        dev=selected(); old=dev.address if dev else None
        chosen=helper
        if operation and (not dev or not chosen or not chosen.is_file()):
            msg.set('Select a device and the upstream helper first.');return
        busy=True; controls();msg.set('Reading Bluetooth devices...')
        def worker():
            backend=None
            try:
                backend=WindowsBluetooth()
                if operation:
                    result=cycle(backend,chosen,old,reconnect_only=operation=='connect',status=lambda s:events.put(('status',s)))
                else: result='Select a device to continue.'
            except Exception as exc: result=str(exc)
            try: rows=candidates(backend.devices()) if backend else []
            except Exception as exc: rows=[];result+=f' Refresh failed: {exc}'
            if not operation and backend and not rows and result=='Select a device to continue.':
                result='No paired classic stereo devices with an enabled audio service found.'
            events.put(('done',(rows,old,result)))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        nonlocal busy
        while True:
            try: tag,value=events.get_nowait()
            except queue.Empty: break
            if tag=='status': msg.set(value);continue
            rows,old,result=value; devices[:]=rows
            picker['values']=[f'{d.name} [{d.mac[-5:]}] - '+('Connected' if d.connected else 'Disconnected') for d in devices]
            picker.set('')
            if devices:
                idx=next((i for i,d in enumerate(devices) if d.address==old),None)
                if idx is not None: picker.current(idx)
                elif len(devices)==1: picker.current(0)
            busy=False;msg.set(result);controls()
        root.after(100,poll)
    def close():
        if busy: msg.set('Wait for the current Bluetooth operation to finish before closing.')
        else: root.destroy()
    buttons={}
    for label,action in [('Refresh',task),('Choose helper',choose),('Reconnect for sync',lambda:task('cycle')),('Reconnect only',lambda:task('connect'))]:
        buttons[label]=ttk.Button(rack,text=label,command=action); buttons[label].pack(side='left',padx=(0,6))
    picker.bind('<<ComboboxSelected>>',lambda _:controls())
    root.protocol('WM_DELETE_WINDOW',close)
    controls(); root.after(50,task); root.after(100,poll); root.mainloop()

if __name__=='__main__':main()
