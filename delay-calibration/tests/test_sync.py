import tempfile
import unittest
from pathlib import Path
from sync_core import Profile, Fifo, Click, delays, find_unique
from audio_engine import Engine

FRAME = b'abcd'
P = Profile('Capture', 'Cable', 'A', 'B', -21)

class FakeStream:
    def __init__(self, **kw):
        self.active = False
        self.closed = False
        self.callback = kw['callback']
    def start(self): self.active = True
    def abort(self): self.active = False
    def close(self): self.closed = True

class FakeAudio:
    RawInputStream = RawOutputStream = FakeStream
    def __init__(self): self.names = ['Capture', 'A', 'B', 'Cable']
    def query_hostapis(self): return [{'name': 'Windows WASAPI'}]
    def query_devices(self):
        return [dict(name=name, hostapi=0, default_samplerate=48000,
                     max_input_channels=2 if i == 0 else 0,
                     max_output_channels=0 if i == 0 else 2) for i,name in enumerate(self.names)]
    def WasapiSettings(self, **kw): return kw
    def check_input_settings(self, **kw): pass
    def check_output_settings(self, **kw): pass

class SyncTests(unittest.TestCase):
    def test_sign_and_limits(self):
        self.assertEqual(delays(21), (21,0))
        self.assertEqual(delays(-21), (0,21))
        for value in (501,-501,True,2.1):
            with self.assertRaises(ValueError): delays(value)

    def test_profile_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'data' / 'profile.json'
            P.save(path)
            self.assertEqual(Profile.load(path), P)
            Profile('C', 'Cable', 'A', 'B', 5).save(path)
            self.assertEqual(Profile.load(path).offset_ms, 5)
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_reject_feedback_and_same_output(self):
        for p in (Profile('C','Cable','Cable','B',0), Profile('C','Cable','A','A',0)):
            with self.assertRaises(ValueError): p.validate()

    def test_duplicate_and_missing_devices(self):
        d = dict(name='X', max_output_channels=2)
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            find_unique([(1,d),(2,d)], 'X', 'max_output_channels')
        with self.assertRaisesRegex(ValueError,'unavailable'):
            find_unique([(1,d)], 'Z', 'max_output_channels')

    def test_fine_delay_within_block(self):
        a, b = Fifo(1000,0,0), Fifo(1000,1,0)
        for q in (a,b): q.put(FRAME * 4)
        self.assertEqual(a.get(16), FRAME * 4)
        self.assertEqual(b.get(16), bytes(4) + FRAME * 3)
        b.put(FRAME * 4)
        self.assertEqual(b.get(16), FRAME * 4)

    def test_ring_wrap_under_and_over(self):
        q = Fifo(10,0,0)
        q.put(FRAME * 8)
        self.assertEqual(q.get(24), FRAME * 6)
        payload = b'1234' * 6
        q.put(payload)
        self.assertEqual(q.get(32), FRAME * 2 + payload)
        self.assertEqual(q.get(8),bytes(8))
        self.assertEqual(q.under,1)
        q.put(FRAME * 11)
        self.assertEqual(q.over,1)
        self.assertEqual(q.size,0)

    def test_click_period_and_lengths(self):
        c = Click(48000)
        a, b = c.read(48000), c.read(48000)
        self.assertEqual(a,b)
        self.assertEqual(len(a),192000)
        self.assertTrue(any(a))
        self.assertEqual(len(c.read(120001)),480004)

    def test_engine_music_and_stop(self):
        sd = FakeAudio()
        e = Engine(sd)
        e.start(P,'music')
        self.assertEqual(len(e.streams),3)
        capture,a,b = e.streams
        capture.callback(FRAME*9000,9000,None,False)
        out = bytearray(1920)
        a.callback(out,480,None,False)
        self.assertEqual(out, FRAME*480)
        self.assertIn('Buffer alerts: 0',e.health())
        e.stop()
        self.assertTrue(all(s.closed for s in (capture,a,b)))

    def test_engine_does_not_replace_on_invalid_route(self):
        sd=FakeAudio(); e=Engine(sd)
        e.start(P,'a')
        self.assertEqual(len(e.streams),2)
        old=e.streams[:]
        sd.names[2]='Disconnected'
        with self.assertRaisesRegex(ValueError,'unavailable'):
            e.start(P,'music')
        self.assertEqual(e.streams,old)
        self.assertTrue(all(s.active for s in old))
        e.stop()

if __name__ == '__main__': unittest.main()
