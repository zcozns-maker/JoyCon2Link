"""One loopback version request. Never subscribe to input or rumble."""
import socket
import struct
import time

from joycon2link.dsu import codec


def request():
    data = bytearray(struct.pack("<4sHHIII", codec.MAGIC_CLIENT, codec.PROTOCOL_VERSION,
                                 4, 0, 0x4a43324c, codec.TYPE_VERSION))
    struct.pack_into("<I", data, 8, codec.crc32(data))
    return bytes(data)


def response(packet):
    msg = codec.decode(packet)
    if (not msg.crc_ok or msg.magic != codec.MAGIC_SERVER or msg.msg_type != codec.TYPE_VERSION
            or msg.length != 6 or len(packet) != 22):
        raise ValueError("Unexpected DSU reply")
    return struct.unpack("<H", msg.payload)[0]


class LocalCheck:
    def __init__(self, host, port):
        if host not in ("localhost", "127.0.0.1", "0.0.0.0", "::", "::1") or not 0 < port <= 65535:
            raise ValueError("Only local DSU endpoints can be checked.")
        v6 = ":" in host
        self.sock = socket.socket(socket.AF_INET6 if v6 else socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.setblocking(False)
            self.sock.connect(("::1" if v6 else "127.0.0.1", port))
            self.sock.send(request())
            self.deadline = time.monotonic() + 1
        except OSError:
            self.close()
            raise

    def poll(self):
        try:
            version = response(self.sock.recv(256))
            return f"Local DSU protocol {version} responded. Test motion in game separately."
        except BlockingIOError:
            if time.monotonic() < self.deadline:
                return None
        except (OSError, ValueError):
            pass
        return "No valid DSU reply. Check the server and configured port."

    def close(self):
        self.sock.close()
