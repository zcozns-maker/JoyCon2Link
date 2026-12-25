"""Entry point shared by the Linux desktop and Deck bundles."""
import sys

if "--check-linux" in sys.argv:
    from check_linux import main
    main()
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
