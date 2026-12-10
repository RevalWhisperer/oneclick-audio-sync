"""Windows shared-mode WASAPI backend. No Windows routing changes."""
from sync_core import Click, Fifo, delays, find_unique


class Engine:
    def __init__(self, sd):
        self.sd = sd
        self.streams = []
        self.buffers = []
        self.warnings = 0
        self.blocks = 0
        self.mode = 'idle'
        self.rate = None

    def devices(self):
        host = next((i for i, d in enumerate(self.sd.query_hostapis())
                     if 'wasapi' in d['name'].lower()), None)
        if host is None:
            raise RuntimeError('Windows WASAPI was not found.')
        return [(i, d) for i, d in enumerate(self.sd.query_devices()) if d['hostapi'] == host]

    def start(self, profile, mode):
        profile.validate()
        if mode not in ('music', 'test', 'a', 'b'):
            raise ValueError('Unknown playback mode.')
        devices = self.devices()
        source = find_unique(devices, profile.source, 'max_input_channels')
        find_unique(devices, profile.cable_playback, 'max_output_channels')
        routes = [(p, find_unique(devices, name, 'max_output_channels'), delay)
                  for p, name, delay in zip(('a', 'b'), (profile.a, profile.b), delays(profile.offset_ms))
                  if mode not in ('a', 'b') or p == mode]
        settings = self.sd.WasapiSettings(auto_convert=True)
        rate = int(dict(devices)[source]['default_samplerate'])
        fmt = dict(samplerate=rate, channels=2, dtype='int16', extra_settings=settings)
        self.sd.check_input_settings(device=source, **fmt)
        for _, index, _ in routes:
            self.sd.check_output_settings(device=index, **fmt)
        self.stop()
        try:
            self.warnings = self.blocks = 0
            self.rate = rate
            self.buffers = [Fifo(rate, delay) for _, _, delay in routes]
            queues = tuple(self.buffers)
            click = Click(rate) if mode != 'music' else None

            def capture(indata, frames, time_info, status):
                self.blocks += 1
                if status:
                    self.warnings += 1
                payload = click.read(frames) if click else bytes(indata)
                for queue in queues:
                    queue.put(payload)

            def render(queue):
                def callback(outdata, frames, time_info, status):
                    if status:
                        self.warnings += 1
                    outdata[:] = queue.get(len(outdata))
                return callback

            stream = self.sd.RawInputStream(device=source, latency='low', callback=capture, **fmt)
            self.streams.append(stream)
            for (_, index, _), queue in zip(routes, queues):
                self.streams.append(self.sd.RawOutputStream(device=index, latency='low',
                                                            callback=render(queue), **fmt))
            # Start renderers before capture so both consume initial silence.
            for out in self.streams[1:]:
                out.start()
            stream.start()
            self.mode = mode
        except Exception:
            self.stop()
            raise

    def stop(self):
        streams, self.streams = self.streams, []
        for stream in streams:
            try:
                stream.abort()
            except Exception:
                pass
            finally:
                try:
                    stream.close()
                except Exception:
                    pass
        self.mode = 'idle'

    def health(self):
        if not self.streams:
            return ''
        if not all(s.active for s in self.streams):
            raise RuntimeError('An audio stream stopped. Reconnect the device and retry.')
        n = self.warnings + sum(q.under + q.over for q in self.buffers)
        return f'{self.rate:,} Hz | Buffer alerts: {n} (not a sync measurement)'
