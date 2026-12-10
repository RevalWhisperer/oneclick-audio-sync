import tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
from settings import Settings,fingerprint,verify_helper
sys.path.insert(0,str(Path(__file__).resolve().parent/'bluetooth-reconnect'))
from bluetooth import Demo, Device, HelperError, WindowsBluetooth, cycle, helper_args, signed_exit

class StudioTests(unittest.TestCase):
    def test_missing_settings_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(Settings.load(Path(d)/'settings.json'),Settings())
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'nested'/'settings.json'
            s=Settings(2,'helper','f'*64,True);s.save(f)
            self.assertEqual(Settings.load(f),s)
            self.assertEqual(list(f.parent.iterdir()),[f])
    def test_reject_invalid_address_and_flags(self):
        for s in (Settings(True),Settings(2**48),Settings(apply_audio=1),Settings(2,'helper','broken')):
            with self.assertRaises(ValueError):s.validate()
    def test_helper_content_changes_detected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'BluetoothDevicePairing.exe';p.write_bytes(b'fixture')
            s=Settings(2,str(p),fingerprint(p));self.assertEqual(verify_helper(s),p)
            p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'changed'):verify_helper(s)
    def test_demo_cycle_has_no_real_helper_call(self):
        with patch('bluetooth.time.sleep'), patch('bluetooth.subprocess.Popen') as proc:
            result=cycle(Demo(),Path('demo'),1)
            self.assertIn('reconnected',result);proc.assert_not_called()

    def test_v13_exact_arguments(self):
        device=Device(0x001122334455,'Fixture',True,True,True)
        tail=['--mac','00:11:22:33:44:55','--type','Bluetooth']
        self.assertEqual(helper_args('disconnect',device),['disconnect-bluetooth-audio-device-by-mac']+tail)
        self.assertEqual(helper_args('connect',device),['pair-by-mac']+tail)

    def test_v13_mock_subprocess_and_signed_exit(self):
        from subprocess import CompletedProcess
        backend=WindowsBluetooth.__new__(WindowsBluetooth)
        output=[];backend.capture=output.append
        with patch('bluetooth.subprocess.run',return_value=CompletedProcess([],4294967295,b'',b"Required option 'type' is missing.")) as call:
            with self.assertRaises(HelperError) as error:
                backend.command(Path('helper.exe'),'disconnect',Demo().devices()[0])
            self.assertEqual(call.call_args.args[0][-2:],['--type','Bluetooth'])
            self.assertEqual(error.exception.code,-1)
            self.assertTrue(error.exception.parser_error)
        self.assertIn('exit code -1', output[0]);self.assertEqual(signed_exit(0),0)

    def test_parser_error_stops_before_wait_or_connect(self):
        model=Demo();notes=[]
        with patch.object(model,'command',side_effect=HelperError('disconnect',-1,"Required option 'type' is missing.")) as command:
            with self.assertRaises(HelperError):
                cycle(model,Path('demo'),1,status=notes.append)
            self.assertEqual(command.call_count,1)
        self.assertFalse(any('Waiting' in note for note in notes))
