#!/usr/bin/env python3
"""Send the WiFi credentials to a Hi-Flying module (HF-LPB100/LPB130...) that is
in SmartLink mode (WiFi LED blinking fast), without any phone app.

Implements the "SmartLink v7 multicast" protocol, as found in the Hi-Flying
SmartLink library (used by the Chacon Home app): the SSID and password are
encoded in the destination address (239.46.x.x) and in the length of UDP
multicast packets, port 6000. The module listens in monitor mode and decodes
them, it does not need to be connected to anything.

Usage (the PC must be connected, by WiFi, to the 2.4GHz network the module has
to join):

    python tools/hf_smartlink.py --ssid MyNetwork --password MyKey --local-ip 192.168.1.20

--local-ip is the IPv4 address of the PC on that WiFi network (needed on
Windows when several network cards exist). Press Ctrl+C when the module LED
stops blinking fast (it joined the network): look for its IP in the router.

    python tools/hf_smartlink.py --selftest     # check the encoding only
"""
import argparse
import hashlib
import socket
import sys
import time

PORT = 6000


def build_payload(ssid, password, others=""):
    ssid_b = ssid.encode("utf-8")
    pw = password
    if others:
        pw += chr(27) + others
    pw_b = pw.encode("utf-8")
    pmk = hashlib.pbkdf2_hmac("sha1", pw.encode("utf-8"), ssid_b, 4096, 32) if (ssid and pw) else b""
    data = bytes([len(ssid_b), len(pw_b), len(pmk), 0]) + ssid_b + pw_b + pmk
    if len(data) % 2:
        data += b"\0"
    return data


def packets(data):
    """(destination address, payload size) of the packets of one round."""
    out = [("239.48.0.0", 30)] * 5
    for i in range(len(data) // 2):
        out.append(("239.46.%d.%d" % (data[2 * i], data[2 * i + 1]), 30 + i))
    return out


def decode(pkts):
    """Rebuild (ssid, password) from the packets: used by the self test."""
    body = [p for p in pkts if p[0].startswith("239.46.")]
    data = b""
    for addr, size in sorted(body, key=lambda p: p[1]):
        a = addr.split(".")
        data += bytes([int(a[2]), int(a[3])])
    ls, lp = data[0], data[1]
    return data[4:4 + ls].decode(), data[4 + ls:4 + ls + lp].decode()


def selftest():
    data = build_payload("MyNetwork", "secret-key-1234")
    pk = packets(data)
    assert decode(pk) == ("MyNetwork", "secret-key-1234"), decode(pk)
    assert all(p[1] == 30 + i for i, p in enumerate(pk[5:]))
    print("selftest ok: %d packets per round, payload %d bytes" % (len(pk), len(data)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ssid")
    ap.add_argument("--password", default="")
    ap.add_argument("--local-ip", help="IPv4 address of the PC on the WiFi network")
    ap.add_argument("--others", default="", help="optional custom data (leave empty)")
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

    pk = packets(build_payload(a.ssid, a.password, a.others))
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)
    if a.local_ip:
        s.bind((a.local_ip, 0))
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(a.local_ip))

    print("Sending SmartLink to '%s' for %ds (Ctrl+C to stop)..." % (a.ssid, a.duration))
    end = time.time() + a.duration
    try:
        while time.time() < end:
            for i, (addr, size) in enumerate(pk):
                s.sendto(bytes(size), (addr, PORT))
                time.sleep(0.01)
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    print("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
