#!/usr/bin/env python3
"""
Interra port-9741 handshake reconnaissance tool.

Run this from a machine with real network access to the Interra interface
(e.g. the Claude desktop app on your home network, or any host that can reach
the public IP). It does NOT assume the protocol — it observes.

Strategy (in order):
  1. TCP connect, then STAY SILENT and read first. Many custom KNX/automation
     protocols (and Interra's) send a greeting/challenge before the client
     speaks. Capturing that banner is the single most useful clue.
  2. If the server is silent, send the credentials in several common framings
     and hexdump whatever comes back.
  3. Repeat the read-first probe over UDP.

Everything received is printed as hex + ASCII so the byte structure is visible.
Edit HOST/PORT/USER/PW below if needed.
"""
import socket, sys, time

HOST = "46.196.180.162"   # or "192.168.1.141" when on the home LAN
PORT = 9741
USER = "emre"
PW   = "12345678"
DEVICE_USER = "Emre"      # the display name shown in the app ("Try to connect Emre")


def hexdump(data: bytes, prefix="    "):
    if not data:
        print(prefix + "(no bytes)")
        return
    for i in range(0, len(data), 16):
        chunk = data[i:i+16]
        hexs = " ".join(f"{b:02x}" for b in chunk)
        ascii_ = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"{prefix}{i:04x}  {hexs:<48}  {ascii_}")


def read_all(sock, timeout=4.0, cap=4096):
    sock.settimeout(timeout)
    buf = b""
    try:
        while len(buf) < cap:
            chunk = sock.recv(2048)
            if not chunk:
                break
            buf += chunk
            # small grace pause in case more is coming
            sock.settimeout(0.8)
    except socket.timeout:
        pass
    except Exception as e:
        print(f"    read error: {type(e).__name__}: {e}")
    return buf


def tcp_listen_first():
    print(f"\n=== TCP {HOST}:{PORT} — connect then READ FIRST (server greeting?) ===")
    try:
        s = socket.create_connection((HOST, PORT), timeout=8)
    except Exception as e:
        print(f"    connect failed: {type(e).__name__}: {e}")
        return None
    print("    connected. Listening 5s for an unprompted greeting/challenge...")
    greeting = read_all(s, timeout=5.0)
    print("    <<< server said:")
    hexdump(greeting)
    return s, greeting


def tcp_try_credentials():
    """After observing the greeting, try a few plausible credential framings."""
    # candidate payloads — extend these once the greeting reveals the format
    candidates = [
        ("newline user/pass",      f"{USER}\n{PW}\n".encode()),
        ("CRLF user/pass",         f"{USER}\r\n{PW}\r\n".encode()),
        ("space separated",        f"{USER} {PW}\n".encode()),
        ("colon separated",        f"{USER}:{PW}\n".encode()),
        ("json-ish",               f'{{"user":"{USER}","pass":"{PW}"}}'.encode()),
        ("display-name + creds",   f"{DEVICE_USER}\n{USER}\n{PW}\n".encode()),
    ]
    for label, payload in candidates:
        print(f"\n=== TCP try: {label} ===")
        try:
            s = socket.create_connection((HOST, PORT), timeout=8)
        except Exception as e:
            print(f"    connect failed: {type(e).__name__}: {e}")
            continue
        # read any greeting first
        pre = read_all(s, timeout=2.5)
        if pre:
            print("    <<< greeting before send:")
            hexdump(pre)
        print("    >>> sending:")
        hexdump(payload)
        try:
            s.sendall(payload)
        except Exception as e:
            print(f"    send failed: {type(e).__name__}: {e}")
            s.close(); continue
        resp = read_all(s, timeout=4.0)
        print("    <<< response:")
        hexdump(resp)
        s.close()
        time.sleep(0.3)


def udp_probe():
    print(f"\n=== UDP {HOST}:{PORT} — send minimal probe, read reply ===")
    for label, payload in [("empty", b"\x00"), ("newline creds", f"{USER}\n{PW}\n".encode())]:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(4)
        try:
            s.sendto(payload, (HOST, PORT))
            d, a = s.recvfrom(2048)
            print(f"    [{label}] reply from {a}:")
            hexdump(d)
        except socket.timeout:
            print(f"    [{label}] no UDP reply (timeout)")
        except Exception as e:
            print(f"    [{label}] {type(e).__name__}: {e}")
        finally:
            s.close()


if __name__ == "__main__":
    print(f"Interra 9741 recon -> {HOST}:{PORT}  user={USER}")
    res = tcp_listen_first()
    if res is not None:
        res[0].close()
    tcp_try_credentials()
    udp_probe()
    print("\nDone. Share the hex output back so the handshake can be decoded.")
