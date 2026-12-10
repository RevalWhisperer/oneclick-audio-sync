import os, sys, queue, threading, subprocess
from pathlib import Path
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from settings import Settings, fingerprint, verify_helper
from windows_controls import combined, desktop_shortcut, remove_delay, restore_delay, save_delay, voicemeeter_request
ROOT=Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
sys.path.insert(0,str(ROOT/'bluetooth-reconnect'))
from bluetooth import Device, WindowsBluetooth, candidates, cycle
from speaker_group import reconnect_group, verify_group

class Demo:
    def __init__(self): self.links={1:True,2:True}
    @property
    def connected(self): return self.links[1]
    def devices(self):
        return [Device(i,f'Demo speaker {i}',state,True,True) for i,state in self.links.items()]
    def command(self,helper,action,device): self.links[device.address]=action=='connect'

class Dashboard:
    def __init__(self,root,demo=False,auto=None):
        self.root=root; self.demo=demo; self.auto=auto
        self.backend=Demo() if demo else None
        self.rows=[];self.busy=False;self.events=queue.Queue();self.notes=[];self.helper_output=[]
        self.config=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'OneClickAudioSync'/'dashboard.json'
        self.settings=Settings(); initial='Select a paired stereo audio device.'
        if not demo:
            try:self.settings=Settings.load(self.config)
            except (ValueError,TypeError,OSError) as e:initial=f'Saved settings could not be loaded: {type(e).__name__}.'
        root.title('OneClick Audio Sync | v121'); root.minsize(790,590)
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.icon=tk.PhotoImage(file=str(ROOT/'assets/logo.png')).subsample(8,8)
        root.iconphoto(True,self.icon)
        head=tk.Frame(root,bg='#0b182a',padx=18,pady=14);head.pack(fill='x')
        tk.Label(head,image=self.icon,bg='#0b182a').pack(side='left',padx=(0,14))
        txt=tk.Frame(head,bg='#0b182a');txt.pack(side='left')
        tk.Label(txt,text='OneClick Audio Sync',font=('Segoe UI',19,'bold'),fg='#effaff',bg='#0b182a').pack(anchor='w')
        tk.Label(txt,text='DEMO MODE | No real devices touched' if demo else 'v121 | Bluetooth reconnect and audio delay',fg='#68efd9',bg='#0b182a').pack(anchor='w')
        tk.Label(txt,text='by RevalWhisperer',fg='#effaff',bg='#0b182a').pack(anchor='w')
        view=ttk.Frame(root,padding=16);view.pack(fill='both',expand=True)
        box=ttk.LabelFrame(view,text='1. Select a Bluetooth audio device',padding=10);box.pack(fill='x')
        self.picker=ttk.Combobox(box,state='readonly');self.picker.pack(side='left',fill='x',expand=True,padx=(0,8));self.picker.bind('<<ComboboxSelected>>',lambda _:self.controls())
        self.refresh=ttk.Button(box,text='Refresh',command=lambda:self.run('list'));self.refresh.pack(side='left')
        box=ttk.LabelFrame(view,text='2. Reconnect or save this setup',padding=10);box.pack(fill='x',pady=8)
        actions=ttk.Frame(box);actions.pack(fill='x')
        self.buttons={}
        for key,label,fn in [('helper','Choose helper',self.choose),('cycle','Reconnect',lambda:self.run('cycle')),('connect','Reconnect only',lambda:self.run('connect')),('save','Save setup',self.save),('forget','Forget setup',self.forget)]:
            b=ttk.Button(actions,text=label,command=fn);b.pack(side='left',padx=(0,6));self.buttons[key]=b
        self.helper_label=tk.StringVar();ttk.Label(box,textvariable=self.helper_label).pack(anchor='w',pady=(8,0));self.set_helper_label()
        audio=ttk.LabelFrame(view,text='3. Audio delay (optional)',padding=10);audio.pack(fill='x')
        self.apply=tk.BooleanVar(value=self.settings.apply_audio)
        self.check=ttk.Checkbutton(audio,text='Launch saved delay profile after reconnect',variable=self.apply);self.check.pack(side='left')
        self.calibrate=ttk.Button(audio,text='Open delay calibration',command=lambda:self.open_audio(False));self.calibrate.pack(side='right')
        vm=ttk.LabelFrame(view,text='Voicemeeter and one-click shortcut',padding=10);vm.pack(fill='x',pady=8)
        self.vm_buttons={}
        for key,label,fn in [('vm','Restart Audio Engine',lambda:self.run('vm')),('combined','Reconnect + Restart Engine',lambda:self.run('combined'))]:
            button=ttk.Button(vm,text=label,command=fn);button.pack(side='left',padx=(0,8));self.vm_buttons[key]=button
        delay_row=ttk.Frame(vm);delay_row.pack(fill='x',pady=(9,0))
        ttk.Label(delay_row,text='Voicemeeter output:').pack(side='left')
        self.delay_bus=ttk.Combobox(delay_row,values=('A1','A2','A3','A4','A5'),state='readonly',width=4)
        self.delay_bus.current(0);self.delay_bus.pack(side='left',padx=8)
        self.vm_buttons['zero']=ttk.Button(delay_row,text='Remove Delay now',command=lambda:self.run('zero',int(self.delay_bus.get()[1:])))
        self.vm_buttons['zero'].pack(side='left')
        row=ttk.Frame(vm);row.pack(fill='x',pady=(7,0))
        for key,label,fn in [('restore','Restore Delay now',lambda:self.run('restore',int(self.delay_bus.get()[1:]))),('restore_value','Set Restore Value',self.restore_value)]:
            button=ttk.Button(row,text=label,command=fn);button.pack(side='left',padx=(0,8));self.vm_buttons[key]=button
        shortcuts=ttk.LabelFrame(view,text='Desktop shortcuts',padding=10);shortcuts.pack(fill='x',pady=(0,6))
        ttk.Label(shortcuts,text='Shortcut mode:').pack(side='left')
        self.shortcut_mode=ttk.Combobox(shortcuts,values=('No Delay','Added Delay','Bluetooth + Restart'),state='readonly',width=23)
        self.shortcut_mode.current(0);self.shortcut_mode.pack(side='left',padx=8)
        self.shortcut_mode.bind('<<ComboboxSelected>>',lambda _:self.controls())
        self.vm_buttons['shortcut']=ttk.Button(shortcuts,text='Add desktop shortcut',command=self.add_selected_shortcut)
        self.vm_buttons['shortcut'].pack(side='left')
        group=ttk.LabelFrame(view,text='Bluetooth speaker group (experimental)',padding=10);group.pack(fill='x',pady=(0,6))
        ttk.Label(group,text='Click each device to select or deselect it. This does not change mixer routing.').pack(anchor='w')
        self.group_list=tk.Listbox(group,height=3,selectmode='multiple',exportselection=False)
        self.group_list.pack(fill='x',pady=4)
        self.group_list.bind('<<ListboxSelect>>',lambda _:self.controls())
        group_actions=ttk.Frame(group);group_actions.pack(fill='x')
        for key,label in [('group','Reconnect selected speakers'),('group_vm','Reconnect group + Restart Engine')]:
            button=ttk.Button(group_actions,text=label,command=lambda op=key:self.run(op))
            button.pack(side='left',padx=(0,8));self.vm_buttons[key]=button
        self.status=tk.StringVar(value=initial)
        ttk.Label(view,textvariable=self.status,wraplength=640,justify='left').pack(anchor='w',pady=8)
        foot=ttk.Frame(view);foot.pack(fill='x')
        ttk.Label(foot,text='Session diagnostics (no device names, addresses, or paths)').pack(side='left')
        ttk.Button(foot,text='Copy diagnostics',command=self.copy).pack(side='right')
        ttk.Button(foot,text='Helper output',command=self.show_output).pack(side='right',padx=5)
        self.log=tk.Text(view,height=5,wrap='word',state='disabled');self.log.pack(fill='both',expand=True,pady=(6,0))
        self.controls();root.after(75,lambda:self.run('list'));root.after(80,self.poll)

    def set_helper_label(self):
        self.helper_label.set('Demo helper active' if self.demo else ('Helper configured; fingerprint checked before use' if self.settings.helper else 'No helper configured. Refresh and device selection still work.'))
    def selected(self):
        i=self.picker.current();return self.rows[i] if 0<=i<len(self.rows) else None
    def controls(self):
        d=self.selected();h=self.demo or bool(self.settings.helper)
        self.picker.configure(state='disabled' if self.busy else 'readonly')
        for widget,ok in [(self.refresh,True),(self.buttons['helper'],not self.demo),(self.buttons['cycle'],d and d.connected and h),(self.buttons['connect'],d and not d.connected and h),(self.buttons['save'],d and h),(self.buttons['forget'],not self.demo),(self.calibrate,not self.demo),(self.check,not self.demo)]:
            widget.configure(state='normal' if ok and not self.busy else 'disabled')
        for key,ok in [('vm',not self.demo),('combined',not self.demo and bool(d and h)),('shortcut',not self.demo and (self.shortcut_mode.get()!='Bluetooth + Restart' or bool(d and h))),('zero',not self.demo),('restore',not self.demo),('restore_value',not self.demo)]:
            self.vm_buttons[key].configure(state='normal' if ok and not self.busy else 'disabled')
        self.shortcut_mode.configure(state='disabled' if self.busy or self.demo else 'readonly')
        count=len(self.group_list.curselection())
        self.group_list.configure(state='disabled' if self.busy else 'normal')
        for key in ('group','group_vm'):
            enable=count>=2 and h and not self.busy and (not self.demo or key=='group')
            self.vm_buttons[key].configure(state='normal' if enable else 'disabled')
    def add_selected_shortcut(self):
        mode=self.shortcut_mode.get()
        if mode=='Bluetooth + Restart': self.shortcut()
        elif mode=='No Delay': self.delay_shortcut(False)
        elif mode=='Added Delay': self.delay_shortcut(True)
        else: self.status.set('Choose a shortcut mode first.')
    def shortcut(self):
        try:
            selected=self.selected()
            if selected is None: raise ValueError('Select a Bluetooth device first.')
            saved=replace(self.settings,address=selected.address,apply_audio=self.apply.get())
            verify_helper(saved)
            desktop_shortcut(ROOT,prepare=lambda:saved.save(self.config))
            self.settings=saved;self.controls()
            self.status.set('Combined desktop shortcut ready for the selected device.')
            self.note('Combined desktop shortcut created or updated.')
        except Exception as exc:self.status.set(f'Could not create shortcut: {exc}')

    def restore_value(self):
        bus=int(self.delay_bus.get()[1:])
        value=simpledialog.askfloat('Set Restore Value',f'Enter the previous delay for A{bus} in ms (0 < value <= 500). This does not change live audio.',parent=self.root,minvalue=0,maxvalue=500)
        if value is None:return
        try:
            save_delay(bus,value)
            self.status.set(f'Restore value for A{bus}: {value:g} ms. No live delay changed.')
        except Exception as exc:self.status.set(f'Could not save restore value: {exc}')

    def delay_shortcut(self, restore=False):
        try:
            bus=int(self.delay_bus.get()[1:]);desktop_shortcut(ROOT,bus,restore=restore)
            action='Restore' if restore else 'Remove'
            self.status.set(f'{action} A{bus} delay desktop shortcut ready. No delay changed yet.')
            self.note(f'{action}-delay desktop shortcut created or updated.')
        except Exception as exc:self.status.set(f'Could not create delay shortcut: {exc}')

    def note(self,s):
        self.notes=(self.notes+[s])[-40:];self.log.configure(state='normal');self.log.delete('1.0','end');self.log.insert('end','\n'.join(self.notes));self.log.configure(state='disabled');self.log.see('end')
    def copy(self):
        self.root.clipboard_clear();self.root.clipboard_append('OneClick Audio Sync | v121\n'+'\n'.join(self.notes));self.status.set('Session diagnostics copied.')
    def show_output(self):
        window=tk.Toplevel(self.root);window.title('Private helper output');window.geometry('695x350')
        ttk.Label(window,text='May contain device names, addresses, or paths. Review before sharing.',padding=8).pack(anchor='w')
        text=tk.Text(window,wrap='word');text.pack(fill='both',expand=True,padx=8,pady=8)
        text.insert('1.0','\n\n'.join(self.helper_output) or 'No helper output captured in this session.')
        text.configure(state='disabled')

    def choose(self):
        value=filedialog.askopenfilename(title='Select BluetoothDevicePairing.exe',filetypes=[('Executable','*.exe')])
        if not value:return
        try:
            p=Path(value).resolve();self.settings=replace(self.settings,helper=str(p),digest=fingerprint(p));self.set_helper_label();self.controls()
        except (ValueError,OSError) as e:self.status.set(str(e))
    def save(self):
        d=self.selected()
        if not d:return
        try:
            if not self.demo:verify_helper(self.settings)
            saved=replace(self.settings,address=d.address,apply_audio=self.apply.get() if not self.demo else False)
            if not self.demo:saved.save(self.config)
            self.settings=saved;self.status.set('Demo selection saved for this session.' if self.demo else 'Setup saved locally. Use Reconnect saved device.cmd to run it again.');self.note('Setup saved.');self.controls()
        except (ValueError,OSError) as e:self.status.set(str(e))
    def forget(self):
        try:self.config.unlink(missing_ok=True)
        except OSError:self.status.set('Could not remove saved setup.');return
        self.settings=Settings();self.apply.set(False);self.set_helper_label();self.controls();self.status.set('Saved setup removed. Bluetooth pairing was not changed.')
    def open_audio(self,apply):
        frozen=getattr(sys,'frozen',False)
        python=Path(sys.executable) if frozen else ROOT/'delay-calibration'/'.venv'/'Scripts'/'pythonw.exe'
        if not python.is_file():
            self.status.set('Run Setup.cmd in delay-calibration first.');self.note('Delay app not installed.');return
        if apply:
            profile=self.config.with_name('profile.json')
            if not profile.is_file():self.status.set('Reconnect finished; no saved delay profile.');self.note('No delay profile found.');return
        try:
            command=[str(python),'--delay'] if frozen else [str(python),str(python.parents[2]/'app.py')]
            subprocess.Popen(command+(['--apply'] if apply else []),cwd=python.parent if frozen else python.parents[2]);self.note('Delay app launch requested.');self.status.set('Delay app launch requested; check its window.')
        except OSError:self.status.set('Could not start delay app.');self.note('Delay app launch failed.')
    def run(self,op,bus=None):
        if self.busy:return
        d=self.selected();address=d.address if d else self.settings.address
        group_ids=tuple(self.rows[i].address for i in self.group_list.curselection())
        self.busy=True;self.controls();self.status.set('Contacting Voicemeeter...' if op in ('vm','zero','restore') else 'Reading Bluetooth devices...');self.note({'list':'Refreshing device list.','cycle':'Reconnect cycle requested.','connect':'Reconnect-only requested.','vm':'Voicemeeter restart requested.','zero':'Voicemeeter output delay reset requested.','restore':'Voicemeeter output delay restore requested.','group':'Group reconnect requested.','group_vm':'Group reconnect and engine restart requested.','combined':'Combined reconnect and restart requested.'}[op])
        settings=self.settings;launch_after=self.apply.get() and op in ('cycle','connect');previous_rows=self.rows[:]
        def worker():
            backend=None;ok=False;rows=[];message='';category=''
            try:
                if op not in ('vm','zero','restore'):backend=self.backend or WindowsBluetooth(capture=lambda s:self.events.put(('helper',s)))
                if op in ('zero','restore'):
                    message=(restore_delay if op=='restore' else remove_delay)(bus);ok=True
                elif op=='vm':
                    voicemeeter_request(status=lambda s:self.events.put(('status',s)));message='Restart request sent. Engine restart is not confirmed by the API; check playback.';ok=True
                elif op=='list':message='Select a paired audio device.'
                elif op in ('group','group_vm'):
                    path=Path('demo') if self.demo else verify_helper(settings)
                    report=lambda m:self.events.put(('status',m))
                    def run_group():
                        return reconnect_group(backend,path,group_ids,report)
                    if op=='group_vm':
                        combined(run_group,report,before_restart=lambda:verify_group(backend,group_ids))
                        message='All selected links were confirmed up; Voicemeeter restart requested. Check playback.'
                    else:message=run_group()
                    ok=True
                else:
                    if address is None:raise ValueError('Select a paired device first.')
                    path=Path('demo') if self.demo else verify_helper(settings)
                    report=lambda m:self.events.put(('status',m))
                    def reconnect():
                        target=next((item for item in backend.devices() if item.address==address),None)
                        only=op=='connect' or (op=='combined' and target is not None and not target.connected)
                        return cycle(backend,path,address,reconnect_only=only,status=report)
                    message=combined(reconnect,report) if op=='combined' else reconnect()
                    ok=True
            except Exception as e:message=str(e);category=type(e).__name__
            try:
                if backend:rows=candidates(backend.devices())
                elif op in ('vm','zero','restore'):rows=previous_rows
            except Exception as e:
                if not category:message=f'Device list refresh failed: {e}';category=type(e).__name__
            if op=='list' and not category and not rows:message='No paired classic stereo audio devices found.'
            self.events.put(('done',(op,address,rows,message,category,ok,launch_after,group_ids)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        while True:
            try:tag,x=self.events.get_nowait()
            except queue.Empty:break
            if tag=='status':self.status.set(x);self.note(x);continue
            if tag=='helper':self.helper_output=(self.helper_output+[x])[-4:];continue
            op,address,self.rows,message,error,ok,launch_after,group_ids=x
            # Use row number in the label, so identical names remain selectable without displaying addresses.
            self.picker['values']=[f'{i+1}. {d.name}  |  '+('Connected' if d.connected else 'Disconnected') for i,d in enumerate(self.rows)]
            self.picker.set('');idx=next((i for i,d in enumerate(self.rows) if d.address==address),None)
            if idx is not None:self.picker.current(idx)
            elif len(self.rows)==1 and not self.auto:self.picker.current(0)
            self.group_list.configure(state='normal');self.group_list.delete(0,'end')
            for i,(device,label) in enumerate(zip(self.rows,self.picker['values'])):
                self.group_list.insert('end',label)
                if device.address in group_ids:self.group_list.selection_set(i)
            self.busy=False;self.controls();self.status.set(message)
            if op in ('group','group_vm'):
                self.note(message if not error else f'Group operation stopped ({error}); see status for details.')
                continue
            self.note(('Disconnection not confirmed; no reconnect sent.' if message.startswith('Disconnection not confirmed.') else 'Reconnection not confirmed.' if message.startswith('Reconnection not confirmed.') else f'Operation failed ({error}).') if error else f'Device list: {len(self.rows)} entries.' if op=='list' else 'Voicemeeter output delay readback confirmed.' if op in ('zero','restore') else 'Voicemeeter restart requested; playback not verified.' if op=='vm' else 'Bluetooth connected; Voicemeeter restart requested.' if op=='combined' else 'Bluetooth link confirmed connected; audio not verified.')
            if self.auto:
                startup=self.auto;self.auto=None
                if op=='list':
                    if idx is None or not self.settings.helper:self.status.set('Saved device or helper unavailable. Select and save a setup first.')
                    else:self.run('combined' if startup=='combined' else ('cycle' if self.rows[idx].connected else 'connect'))
            if ok and launch_after and not self.demo:self.open_audio(True)
        self.root.after(80,self.poll)
    def close(self):
        if self.busy:self.status.set('Wait for the Bluetooth operation to finish before closing.')
        else:self.root.destroy()

def main():
    demo='--demo' in sys.argv[1:];auto=None if demo else ('combined' if '--combined' in sys.argv[1:] else 'reconnect' if '--reconnect' in sys.argv[1:] else None)
    flag=next((a for a in sys.argv[1:] if a.startswith(('--remove-delay=','--restore-delay='))),None)
    root=tk.Tk();handle=None
    if flag and not demo:
        root.withdraw()
        try:
            output=flag.split('=',1)[1]
            if output not in ('A1','A2','A3','A4','A5'): raise ValueError('Invalid output.')
            messagebox.showinfo('OneClick Audio Sync | v121',(restore_delay if flag.startswith('--restore-delay=') else remove_delay)(int(output[1])),parent=root)
        except Exception as exc:
            messagebox.showerror('OneClick Audio Sync | v121',str(exc),parent=root)
        finally:root.destroy()
        return
    if sys.platform=='win32' and not demo:
        import ctypes as c
        from ctypes import wintypes as w
        dll=c.WinDLL('kernel32',use_last_error=True)
        dll.CreateMutexW.argtypes=[c.c_void_p,w.BOOL,w.LPCWSTR];dll.CreateMutexW.restype=w.HANDLE
        dll.CloseHandle.argtypes=[w.HANDLE];dll.CloseHandle.restype=w.BOOL
        handle=dll.CreateMutexW(None,False,r'Local\OneClickAudioSyncDashboard-01');err=c.get_last_error()
        if not handle or err==183:
            root.withdraw();messagebox.showinfo('OneClick Audio Sync','Dashboard already open or unavailable. Use Reconnect in the open window.');root.destroy()
            if handle:dll.CloseHandle(handle)
            return
    try:Dashboard(root,demo,auto);root.mainloop()
    finally:
        if handle:dll.CloseHandle(handle)

if __name__=='__main__':main()
