import sys
from pathlib import Path


def smoke(path):
    # Check the bundled GUI, assets, native audio library and simulated reconnect.
    # Never opens a real Bluetooth link or starts an audio stream.
    import traceback
    try:
        import tkinter as tk
        import sounddevice as sd
        import dashboard
        import app
        from bluetooth import cycle
        root = tk.Tk()
        root.withdraw()
        try:
            screen = dashboard.Dashboard(root, demo=True)
            root.update_idletasks()
            if screen.icon.width() < 16:
                raise RuntimeError('Bundled icon did not load')
            if not any('wasapi' in h['name'].lower() for h in sd.query_hostapis()):
                raise RuntimeError('WASAPI host API not available')
            model = dashboard.Demo()
            result = cycle(model, Path('demo'), 1)
            if not model.connected or 'reconnected' not in result or not callable(app.main):
                raise RuntimeError('Bundled mode failed')
        finally:
            root.destroy()
        path.write_text('OK', encoding='utf-8')
        return 0
    except Exception:
        path.write_text(traceback.format_exc(), encoding='utf-8')
        return 1


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--build-smoke':
        raise SystemExit(smoke(Path(sys.argv[2])))
    if '--delay' in sys.argv[1:]:
        import app
        app.main()
    else:
        import dashboard
        dashboard.main()
