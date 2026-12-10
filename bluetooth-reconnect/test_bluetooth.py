import unittest
from pathlib import Path
from bluetooth import Device, candidates, cycle

A=Device(1,'Speaker',True,True,True)
B=Device(2,'Speaker',True,True,True)
OFF=Device(1,'Speaker',False,True,True)
UNPAIRED=Device(1,'Speaker',False,False,True)
class Mock:
    def __init__(self, fail=None, initial=A):self.dev=initial;self.calls=[];self.t=0;self.fail=fail
    def devices(self):return [self.dev,B]
    def command(self,helper,action,dev):
        self.calls.append((action,dev.address))
        if self.fail==action:return
        self.dev=OFF if action=='disconnect' else A
    def go(self,only=False):
        return cycle(self,Path('helper.exe'),1,only,timeout=.5,clock=lambda:self.t,sleep=self.sleep)
    def sleep(self,dt):self.t+=dt
class Checks(unittest.TestCase):
    def test_audio_only(self):
        self.assertEqual(candidates([OFF,B,Device(3,'Other',True,True,False),UNPAIRED]),[B,OFF])
    def test_same_name_is_not_same_device(self):
        m=Mock(); self.assertIn('reconnected',m.go()); self.assertEqual(m.calls,[('disconnect',1),('connect',1)])
    def test_disconnect_must_be_observed(self):
        m=Mock('disconnect')
        with self.assertRaisesRegex(RuntimeError,'Disconnection not confirmed'):m.go()
        self.assertEqual(m.calls,[('disconnect',1)])
    def test_reconnect_timeout(self):
        m=Mock('connect')
        with self.assertRaisesRegex(RuntimeError,'Reconnection not confirmed'):m.go()
    def test_unpaired_rejected(self):
        m=Mock(initial=UNPAIRED)
        with self.assertRaisesRegex(RuntimeError,'already paired'):m.go(True)
        self.assertEqual(m.calls,[])
    def test_retry(self):
        m=Mock(initial=OFF);m.go(True);self.assertEqual(m.calls,[('connect',1)])
