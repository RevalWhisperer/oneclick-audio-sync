"""Sequential Bluetooth group control. No audio routing or DSP."""
from bluetooth import candidates, cycle


def verify_group(backend, addresses):
    states={d.address:d.connected for d in candidates(backend.devices())}
    missing=[str(i) for i,a in enumerate(addresses,1) if not states.get(a,False)]
    if missing:
        raise RuntimeError('Group link check failed for selection #'+', #'.join(missing)+'. Check device connections; engine restart not requested.')


def reconnect_group(backend, helper, addresses, report=lambda _:None, run=cycle):
    addresses=tuple(addresses)
    if len(addresses)<2 or len(set(addresses))!=len(addresses):
        raise ValueError('Select at least two distinct paired audio devices.')
    initial={d.address:d for d in candidates(backend.devices())}
    if any(a not in initial for a in addresses):
        raise RuntimeError('A selected device is no longer listed. Refresh; no requests sent.')
    for i,address in enumerate(addresses,1):
        report(f'Speaker {i}/{len(addresses)}: checking link.')
        target=next((d for d in candidates(backend.devices()) if d.address==address),None)
        if target is None: raise RuntimeError(f'Speaker {i}/{len(addresses)} is no longer listed. Stopped the group.')
        try:
            run(backend,helper,address,reconnect_only=not target.connected,
                status=lambda m:report(f'Speaker {i}/{len(addresses)}: {m}'))
        except Exception as exc:
            raise RuntimeError(f'Speaker {i}/{len(addresses)}: {exc} Remaining devices were not changed.') from exc
    verify_group(backend,addresses)
    return f'Windows reports all {len(addresses)} selected links connected. Audio playback not verified.'
