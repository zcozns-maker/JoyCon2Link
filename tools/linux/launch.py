"""Entry point shared by the Linux desktop and Deck bundles."""
import sys

if "--check-linux" in sys.argv:
    from check_linux import main
    main()
elif "--runtime-check" in sys.argv:
    # CI only, using an isolated XDG_CONFIG_HOME and no attached controllers.
    import socket
    import struct
    import zlib
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from joycon2link.app import run
    from joycon2link.dsu.codec import MAGIC_CLIENT, PROTOCOL_VERSION, TYPE_VERSION, encode_version

    app = QApplication([])
    packet = bytearray(struct.pack("<4sHHIII", MAGIC_CLIENT, PROTOCOL_VERSION, 4, 0, 7, TYPE_VERSION))
    struct.pack_into("<I", packet, 8, zlib.crc32(packet))
    verified = []

    def check():
        if not any(w.isVisible() for w in app.topLevelWidgets()):
            return
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.settimeout(0.15)
            try:
                client.connect(("127.0.0.1", 26760))
                client.send(packet)
                if client.recv(128) == encode_version(0x4A43324C):
                    verified.append(True)
                    app.quit()
            except OSError:
                pass

    timer = QTimer(app)
    timer.timeout.connect(check)
    timer.start(500)
    QTimer.singleShot(10000, app.quit)
    status = run([])
    if status or not verified:
        raise SystemExit("Window and live DSU endpoint did not start together")
    print("Packaged UCL window and DSU worker verified")
elif "--ui-check" in sys.argv:
    import threading
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from joycon2link.config import AppConfig
    from joycon2link.hub import Hub
    from joycon2link.ui.gui import run_gui
    app = QApplication([])
    QTimer.singleShot(800, app.quit)
    run_gui(Hub(AppConfig()), threading.Event(), skip_setup=True)
    print("UCL UI check completed")
else:
    from joycon2link.__main__ import main
    main()
