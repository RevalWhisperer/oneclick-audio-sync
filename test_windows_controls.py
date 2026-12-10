import unittest
from pathlib import Path
from unittest.mock import Mock
from windows_controls import combined, remove_delay, restore_delay, delay_flag, shortcut_command, voicemeeter_request


class WindowsControlsTests(unittest.TestCase):
    def api(self):
        vm = Mock()
        vm.VBVMR_Login.return_value = 0
        vm.VBVMR_IsParametersDirty.return_value = 0
        vm.VBVMR_SetParameterFloat.return_value = 0
        return vm

    def test_restart_only(self):
        vm = self.api()
        order=[]
        vm.VBVMR_SetParameterFloat.side_effect=lambda *_: order.append('submit') or 0
        vm.VBVMR_Logout.side_effect=lambda: order.append('logout') or 0
        voicemeeter_request(vm,sleep=lambda _:order.append('wait'))
        self.assertEqual(order,['submit']+['wait']*25+['logout'])
        self.assertEqual(vm.VBVMR_IsParametersDirty.call_count,26)
        vm.VBVMR_SetParameterFloat.assert_called_once_with(b'Command.Restart', 1.0)
        vm.VBVMR_Logout.assert_called_once()

    def test_combined_order_and_single_session(self):
        vm = self.api()
        order = []
        vm.VBVMR_SetParameterFloat.side_effect = lambda *_: order.append('engine') or 0
        result=combined(lambda: order.append('bluetooth'),lambda _:None,vm,lambda seconds:order.append('settle' if seconds==1.0 else 'hold'))
        self.assertEqual(order,['bluetooth','settle','engine']+['hold']*25)
        self.assertIn('restart requested', result)
        vm.VBVMR_Login.assert_called_once()
        vm.VBVMR_Logout.assert_called_once()

    def test_failed_bluetooth_does_not_restart_engine(self):
        vm = self.api()
        with self.assertRaisesRegex(RuntimeError,'link failed'):
            combined(Mock(side_effect=RuntimeError('link failed')),Mock(),vm,Mock())
        vm.VBVMR_SetParameterFloat.assert_not_called()
        vm.VBVMR_Logout.assert_called_once()

    def test_closed_voicemeeter_does_not_touch_bluetooth(self):
        vm = self.api()
        vm.VBVMR_Login.return_value = 1
        reconnect=Mock()
        with self.assertRaisesRegex(RuntimeError,'Open Voicemeeter'):
            combined(reconnect,Mock(),vm,Mock())
        reconnect.assert_not_called()
        vm.VBVMR_Logout.assert_called_once()

    def test_rejected_restart_reports_partial_success(self):
        vm=self.api();vm.VBVMR_SetParameterFloat.return_value=-2
        with self.assertRaisesRegex(RuntimeError,'Link returned.*restart failed'):
            combined(lambda:'Link returned.',Mock(),vm,Mock())

    def test_shortcut_modes_and_spaces(self):
        root=Path('Some App')
        exe=root/'OneClickAudioSync.exe'
        self.assertEqual(shortcut_command(root,True,exe),(str(exe),'--combined',str(root),str(exe)+',0'))
        self.assertEqual(shortcut_command(root,False,root/'python.exe')[1],f'"{root / "dashboard.py"}" --combined')

    def test_remove_delay_targets_only_a1_and_checks_readback(self):
        vm=self.api(); states=iter([172.0,172.0,0.0])
        def get(parameter, pointer):
            self.assertEqual(parameter,b'Option.delay[0]')
            pointer._obj.value=next(states);return 0
        vm.VBVMR_GetParameterFloat.side_effect=get
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            path=Path(directory)/'backup.json'
            self.assertIn('Saved 172 ms',remove_delay(1,vm,Mock(),path))
            vm.VBVMR_GetParameterFloat.side_effect=None
            def read_zero(parameter,pointer):
                pointer._obj.value=0;return 0
            vm.VBVMR_GetParameterFloat.side_effect=read_zero
            remove_delay(1,vm,Mock(),path)
            self.assertIn('172.0',path.read_text())
        vm.VBVMR_SetParameterFloat.assert_called_once_with(b'Option.delay[0]',0.0)
        self.assertEqual(vm.VBVMR_Logout.call_count,2)

    def test_unknown_delay_parameter_is_not_written(self):
        vm=self.api();vm.VBVMR_GetParameterFloat.return_value=-3
        with self.assertRaisesRegex(RuntimeError,'nothing was changed'):remove_delay(5,vm,Mock())
        vm.VBVMR_SetParameterFloat.assert_not_called()

    def test_unconfirmed_delay_does_not_claim_success(self):
        vm=self.api()
        def get(parameter, pointer):
            pointer._obj.value=150;return 0
        vm.VBVMR_GetParameterFloat.side_effect=get
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError,'did not read back'):remove_delay(2,vm,Mock(),Path(directory)/'delay.json')
        vm.VBVMR_SetParameterFloat.assert_called_once_with(b'Option.delay[1]',0.0)

    def test_delay_shortcut_arguments_in_both_modes(self):
        root=Path('Some App');flag=delay_flag(1)
        self.assertEqual(shortcut_command(root,True,root/'OneClickAudioSync.exe',flag)[1],'--remove-delay=A1')
        self.assertTrue(shortcut_command(root,False,root/'python.exe',flag)[1].endswith(' --remove-delay=A1'))
        with self.assertRaises(ValueError):delay_flag(0)

    def test_shortcut_uses_current_selection_without_refresh(self):
        import ast
        import tempfile
        from dataclasses import replace
        from types import SimpleNamespace
        from settings import Settings
        source=Path(__file__).with_name('dashboard.py')
        tree=ast.parse(source.read_text(encoding='utf8'))
        cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='Dashboard')
        method=next(node for node in cls.body if isinstance(node,ast.FunctionDef) and node.name=='shortcut')
        events=[]
        def make_link(root, *, prepare):
            prepare();events.append('linked')
        with tempfile.TemporaryDirectory() as d:
            config=Path(d)/'settings.json'
            ui=SimpleNamespace(config=config,settings=Settings(None,'helper','f'*64),selected=lambda:SimpleNamespace(address=42),apply=Mock(),controls=Mock(),status=Mock(),note=Mock())
            ui.apply.get.return_value=False
            ns=dict(replace=replace,verify_helper=Mock(),desktop_shortcut=make_link,ROOT=source.parent)
            exec(compile(ast.Module(body=[method],type_ignores=[]),str(source),'exec'),ns)
            ns['shortcut'](ui)
            self.assertEqual(Settings.load(config).address,42)
            self.assertEqual(events,['linked'])
            ui.controls.assert_called_once()
            self.assertIn('ready',ui.status.set.call_args.args[0])

    def test_restore_saved_value_and_only_selected_bus(self):
        from tempfile import TemporaryDirectory
        from windows_controls import save_delay
        vm=self.api(); states=iter([0,170])
        def get(parameter,pointer):
            self.assertEqual(parameter,b'Option.delay[0]')
            pointer._obj.value=next(states);return 0
        vm.VBVMR_GetParameterFloat.side_effect=get
        with TemporaryDirectory() as directory:
            path=Path(directory)/'backup.json'
            with self.assertRaisesRegex(RuntimeError,'No restore value'):restore_delay(1,vm,Mock(),path)
            save_delay(1,170,path)
            self.assertIn('170 ms',restore_delay(1,vm,Mock(),path))
        vm.VBVMR_SetParameterFloat.assert_called_once_with(b'Option.delay[0]',170.0)
        self.assertEqual(delay_flag(1,True),'--restore-delay=A1')

    def test_desktop_picker_dispatches_to_separate_actions(self):
        import ast
        from types import SimpleNamespace
        source=Path(__file__).with_name('dashboard.py')
        tree=ast.parse(source.read_text(encoding='utf8'))
        cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='Dashboard')
        method=next(node for node in cls.body if isinstance(node,ast.FunctionDef) and node.name=='add_selected_shortcut')
        ns={}
        exec(compile(ast.Module(body=[method],type_ignores=[]),str(source),'exec'),ns)
        for mode, restore in [('No Delay',False),('Added Delay',True),('Bluetooth + Restart',None)]:
            with self.subTest(mode=mode):
                ui=SimpleNamespace(shortcut_mode=Mock(),shortcut=Mock(),delay_shortcut=Mock(),status=Mock())
                ui.shortcut_mode.get.return_value=mode
                ns['add_selected_shortcut'](ui)
                if restore is None:
                    ui.shortcut.assert_called_once_with()
                    ui.delay_shortcut.assert_not_called()
                else:
                    ui.delay_shortcut.assert_called_once_with(restore)
                    ui.shortcut.assert_not_called()

    def test_group_sequential_isolated(self):
        from bluetooth import Device
        from speaker_group import reconnect_group
        b=Mock(); links={1:True,2:False,3:True}; order=[]
        b.devices.side_effect=lambda:[Device(a,'same name',v,True,True) for a,v in links.items()]
        def fake_run(backend,helper,address,reconnect_only,status):
            order.append((address,reconnect_only));links[address]=True
        self.assertIn('all 2',reconnect_group(b,None,[1,2],run=fake_run))
        self.assertEqual(order,[(1,False),(2,True)])
        with self.assertRaisesRegex(RuntimeError,'no requests sent'):
            reconnect_group(b,None,[1,4],run=fake_run)
        self.assertEqual(len(order),2)

    def test_group_detects_link_drop_and_skips_engine(self):
        from bluetooth import Device
        from speaker_group import reconnect_group,verify_group
        b=Mock();links={1:True,2:True}; vm=self.api()
        b.devices.side_effect=lambda:[Device(a,'Speaker',v,True,True) for a,v in links.items()]
        def fake_run(b,h,a,**kwargs):
            if a==2:links[1]=False
        with self.assertRaisesRegex(RuntimeError,'Group link check failed'):
            combined(lambda:reconnect_group(b,None,[1,2],run=fake_run),Mock(),api=vm,sleep=Mock())
        vm.VBVMR_SetParameterFloat.assert_not_called()
        links[1]=True
        def settle(_): links[1]=False
        with self.assertRaisesRegex(RuntimeError,'Group link check failed'):
            combined(lambda:None,Mock(),api=vm,sleep=settle,before_restart=lambda:verify_group(b,[1,2]))
        vm.VBVMR_SetParameterFloat.assert_not_called()
