# UCL for Linux and Steam Deck (x86-64 preview)

Extract the tarball into your home directory. On Linux, run `./UCL`. On Steam Deck start in Desktop Mode and run `./SteamDeck.sh` for a smaller UI. These are native Linux files. Leave Proton off. Both bundles use the same engine. The Deck launcher adjusts Qt scaling.

Run `./UCL --check-linux` for read-only diagnostics. Check that system Bluetooth is on and that your user can access the controller. Virtual pads require writable /dev/uinput. If unavailable, test DSU motion separately. Avoid running the app as root. Close any other app that claims the same controller.

Test one hand at a time, then both together. Confirm that buttons release on unplug, test motion and reconnect, then compare with Steam Input enabled and disabled. On Deck test sleep and wake before trying Gaming Mode. Report the OS version, controller, connection and build. Remove addresses and personal paths.

Build from the project root in a Python 3.11 environment with the Linux extras and PyInstaller installed. Run `bash tools/linux/build.sh`. Desktop Mode is the initial test target. No physical Steam Deck certification is implied.
