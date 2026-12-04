#!/usr/bin/env python3
"""Send the WiFi credentials to a Hi-Flying module (HF-LPB100/LPB130...) that is
in SmartLink mode (WiFi LED blinking fast), without any phone app.

It reproduces the 3 methods used by the Hi-Flying SmartLink library (as found in
the Chacon Home app), all sent at the same time like the app does:

  multicast  SmartLink v7: SSID and password encoded in 239.46.x.x addresses and
             in the length of UDP packets (port 6000)
  airkiss    SmartLink v8 (Airkiss like): data encoded in the length of UDP
             broadcast packets (255.255.255.255:47777)
  sniffer    SmartLink v3: password encoded in the length of UDP broadcast
             packets (47777)

The module listens to the WiFi frames in monitor mode, it does not need to be
connected to anything.

Usage (the PC must be connected, by WiFi, to the 2.4GHz network the module has
to join, and the module LED must blink fast):

    python tools/hf_smartlink.py --ssid MyNetwork --password MyKey --local-ip 192.168.1.20

--local-ip is the IPv4 address of the PC on that WiFi network. Stop with Ctrl+C
when the module LED stops blinking fast (it joined the network): look for its IP
in the router. The script also prints the module address if it answers (UDP 10000).

    python tools/hf_smartlink.py --selftest     # check the encoding only
"""
import argparse
import hashlib
import socket
import sys
import threading
import time

ML_PORT = 6000
BC_PORT = 47777
REPORT_PORT = 10000


# ---------------------------------------------------------------- multicast v7
def build_payload(ssid, password, others=""):
    ssid_b = ssid.encode("utf-8")
    pw = password
    if others:
        pw += chr(27) + others
    pw_b = pw.encode("utf-8")
    pmk = hashlib.pbkdf2_hmac("sha1", pw_b, ssid_b, 4096, 32) if (ssid and pw) else b""
    data = bytes([len(ssid_b), len(pw_b), len(pmk), 0]) + ssid_b + pw_b + pmk
    if len(data) % 2:
        data += b"\0"
    return data


def multicast_round(data):
    """(destination address, payload size) of one round."""
    out = [("239.48.0.0", 30)] * 5
    for i in range(len(data) // 2):
        out.append(("239.46.%d.%d" % (data[2 * i], data[2 * i + 1]), 30 + i))
    return out


def decode_multicast(pkts):
    body = sorted([p for p in pkts if p[0].startswith("239.46.")], key=lambda p: p[1])
    data = b"".join(bytes([int(p[0].split(".")[2]), int(p[0].split(".")[3])]) for p in body)
    ls, lp = data[0], data[1]
    return data[4:4 + ls].decode(), data[4 + ls:4 + ls + lp].decode()


# ---------------------------------------------------------------- airkiss (v8)
def crc8(b):
    c = 0
    for x in b:
        c = (c ^ x) & 255
        for _ in range(8):
            c = ((c >> 1) ^ 0x8C if c & 1 else c >> 1) & 255
    return c


def _itob(v):
    n = 4 if v > 0xFFFFFF else 3 if v > 0xFFFF else 2 if v > 255 else 1
    return bytes((v >> (8 * i)) & 255 for i in range(n))


class Airkiss:
    def __init__(self, ssid, password, others=""):
        ssid_b, pw_b, ot_b = ssid.encode(), password.encode(), others.encode()
        r1 = len(pw_b) + len(ot_b) + 1
        d = pw_b + b"\x1b" + ot_b
        n = r1 + 1 + len(ssid_b)
        msg = d + b"\xaa" + ssid_b
        assert len(msg) == n, (len(msg), n)
        self.magic = bytes([(n >> 4) & 15, ((n >> 0) & 15) | 16,
                            (crc8(ssid_b) >> 4 & 15) | 32, (crc8(ssid_b) & 15) | 48])
        c = crc8(_itob(r1))
        self.prefix = bytes([((r1 >> 4) & 15) | 64, (r1 & 15) | 80, ((c >> 4) & 15) | 96, (c & 15) | 112])
        blocks = (n + 3) // 4
        out = bytearray()
        for i in range(blocks):
            chunk = msg[i * 4:i * 4 + 4]
            blk = bytearray(len(chunk) + 2)
            blk[1] = i
            blk[2:] = chunk
            blk[0] = (crc8(blk[1:]) & 127) | 128
            blk[1] |= 128
            out += blk
        self.data = bytes(out)

    def sizes(self, i):
        if i < 40:
            return [1, 2, 3, 4]
        if i < 60:
            return list(self.magic)
        if i < 80:
            return list(self.prefix)
        ln = (len(self.data) + 5) // 6
        i7 = i - 80
        if i7 // ln >= 15:
            return None
        o = (i7 % ln) * 6
        k = min(6, len(self.data) - o)
        s = [self.data[o], self.data[o + 1]]
        s += [self.data[o + j] + 256 for j in range(2, k)]
        return s[:k]


# ---------------------------------------------------------------- sniffer (v3)
def sniffer_sizes(password, others=""):
    pw = password + (chr(27) + others if others else "")
    vals = [89] + [ord(c) + 76 for c in pw] + [86]
    return 76, vals, len(pw) + 256 + 76


# ---------------------------------------------------------------- senders
class Sender:
    def __init__(self, ssid, password, others, local_ip, modes):
        self.a = (ssid, password, others)
        self.local_ip = local_ip
        self.modes = modes
        self.stop = threading.Event()

    def sock(self, mcast=False):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        if self.local_ip:
            s.bind((self.local_ip, 0))
            if mcast:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(self.local_ip))
        if mcast:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)
        return s

    def sleep(self, t):
        self.stop.wait(t)

    def run_multicast(self):
        s = self.sock(True)
        pk = multicast_round(build_payload(*self.a))
        while not self.stop.is_set():
            for addr, size in pk:
                s.sendto(bytes(size), (addr, ML_PORT))
                self.sleep(0.01)
            self.sleep(0.1)

    def run_airkiss(self):
        s = self.sock()
        ak = Airkiss(*self.a)
        i = 0
        while not self.stop.is_set():
            sz = ak.sizes(i)
            if sz is None:
                i = -1
            else:
                for n in sz:
                    s.sendto(b"\xaa" * (n or 8), ("255.255.255.255", BC_PORT))
                    self.sleep(0.005)
            self.sleep(0.05)
            i += 1

    def run_sniffer(self):
        s = self.sock()
        head, vals, cks = sniffer_sizes(self.a[1], self.a[2])
        dst = ("255.255.255.255", BC_PORT)
        send = lambda n: s.sendto(b"\x05" * n, dst)
        while not self.stop.is_set():
            for _ in range(200):
                if self.stop.is_set():
                    return
                send(head)
                self.sleep(0.01)
            for _ in range(5):
                for k, v in enumerate(vals):
                    for _ in range(3 if k in (0, len(vals) - 1) else 1):
                        send(v)
                        if k != len(vals) - 1:
                            self.sleep(0.05)
                    if k != len(vals) - 1:
                        self.sleep(0.05)
                self.sleep(0.1)
                for j in range(3):
                    send(cks)
                    if j < 2:
                        self.sleep(0.05)
                self.sleep(0.5)

    def start(self):
        th = []
        for m in self.modes:
            t = threading.Thread(target=getattr(self, "run_" + m), daemon=True)
            t.start()
            th.append(t)
        return th


def listen_report(stop):
    """The module may answer on UDP 10000 once connected."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("", REPORT_PORT))
        s.settimeout(1)
    except OSError:
        return
    while not stop.is_set():
        try:
            d, a = s.recvfrom(512)
            print("\nAnswer from %s (%d bytes): the module joined the network" % (a[0], len(d)))
        except socket.timeout:
            pass
        except OSError:
            return


def selftest():
    data = build_payload("MyNetwork", "secret-key-1234")
    pk = multicast_round(data)
    assert decode_multicast(pk) == ("MyNetwork", "secret-key-1234")
    ak = Airkiss("MyNetwork", "secret-key-1234")
    # airkiss: the data blocks must rebuild password, 0x1b, 0xaa, ssid
    d, rebuilt = ak.data, b""
    p = 0
    while p < len(d):
        # blocks are [crc, index, up to 4 bytes]
        blk = d[p:p + 6]
        rebuilt += blk[2:]
        p += len(blk)
    assert rebuilt == b"secret-key-1234" + b"\x1b" + b"\xaa" + b"MyNetwork", rebuilt
    n = len(rebuilt)
    assert ak.magic[0] == (n >> 4 & 15) and ak.magic[1] == ((n & 15) | 16)
    allsz = []
    i = 0
    while True:
        s = ak.sizes(i)
        if s is None:
            break
        allsz += s
        i += 1
    assert all(1 <= x <= 511 for x in allsz)
    head, vals, cks = sniffer_sizes("pw")
    assert vals == [89, ord("p") + 76, ord("w") + 76, 86] and cks == 2 + 256 + 76
    print("selftest ok: multicast %d packets/round, airkiss %d packets/cycle" % (len(pk), len(allsz)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ssid")
    ap.add_argument("--password", default="")
    ap.add_argument("--local-ip", help="IPv4 address of the PC on the WiFi network")
    ap.add_argument("--others", default="", help="optional custom data (leave empty)")
    ap.add_argument("--modes", default="multicast,airkiss,sniffer",
                    help="comma list of multicast,airkiss,sniffer (default: all)")
    ap.add_argument("--duration", type=int, default=120, help="seconds (default 120)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        selftest()
        return 0
    if not a.ssid:
        ap.error("--ssid is required")
    if len(a.ssid.encode()) > 32 or len(a.password.encode()) > 63:
        ap.error("SSID max 32 bytes, password max 63 bytes")
    modes = [m.strip() for m in a.modes.split(",") if m.strip()]
    for m in modes:
        if m not in ("multicast", "airkiss", "sniffer"):
            ap.error("unknown mode " + m)

    snd = Sender(a.ssid, a.password, a.others, a.local_ip, modes)
    th = snd.start()
    threading.Thread(target=listen_report, args=(snd.stop,), daemon=True).start()
    print("Sending SmartLink (%s) to '%s' for %ds (Ctrl+C to stop)..." % (",".join(modes), a.ssid, a.duration))
    try:
        end = time.time() + a.duration
        while time.time() < end:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    snd.stop.set()
    for t in th:
        t.join(2)
    print("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
