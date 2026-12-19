#!/usr/bin/env python3
"""
push_configs.py - push the RwandaTrust Bank config files into running GNS3 nodes.

It reads device sections from the step files (step2-..., step3-...), finds each node's
console port through the GNS3 API, and types the commands one line at a time, waiting
for the device prompt after every line (so no lines are dropped like with big pastes).
It answers [confirm] prompts, runs "write memory", and checks the saved hostname.

Examples:
  python push_configs.py step2-vlans-trunks-mgmt.txt --project "RwandaTrust Bank network" --dry-run
  python push_configs.py step2-vlans-trunks-mgmt.txt --project "RwandaTrust Bank network"
  python push_configs.py step3-routing-dhcp.txt --project "RwandaTrust Bank network" --only HQ-CORE,HQ-EDGE

Needs only Python 3.8+ (no extra packages). Nodes must be started in GNS3, and the
console windows of the target devices should be closed while the script runs.
"""
import argparse
import base64
import json
import os
import re
import socket
import sys
import time
import urllib.parse
import urllib.request

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
PROMPT = re.compile(rb"(?:\A|\n)([\w\-\.]+(?:\([^)\r\n]*\))?[>#]) ?\Z")
PATS = [
    ("prompt", PROMPT),
    ("more", re.compile(rb"--More--\s*\Z")),
    ("confirm", re.compile(rb"\[confirm\]\s*\Z")),
    ("dialog", re.compile(rb"\[yes/no\]:\s*\Z")),
    ("press", re.compile(rb"Press RETURN to get started!?\s*\Z")),
    ("password", re.compile(rb"[Pp]assword:\s*\Z")),
]
# any line the device starts with "% " is an error or warning from the command
ERR = re.compile(r"^% .*|Command rejected", re.I | re.M)
# messages that start with "% " but are normal (RSA key generation)
BENIGN = re.compile(r"^% (Generating|The key modulus|Key pair)", re.I)
SAVE_CMDS = ("write memory", "write", "wr", "copy running-config startup-config")


class Console:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), timeout=5)
        self.s.settimeout(0.5)
        self.buf = b""
        self.prompt = ""

    def _read(self):
        try:
            data = self.s.recv(4096)
        except socket.timeout:
            return b""
        if not data:
            raise ConnectionError("console closed by the node")
        out, i = bytearray(), 0
        while i < len(data):
            b = data[i]
            if b == IAC and i + 1 < len(data):
                cmd = data[i + 1]
                if cmd in (DO, DONT, WILL, WONT) and i + 2 < len(data):
                    opt = data[i + 2]
                    if cmd == DO:
                        self.s.sendall(bytes([IAC, WONT, opt]))
                    elif cmd == WILL:
                        self.s.sendall(bytes([IAC, DONT, opt]))
                    i += 3
                elif cmd == SB:
                    j = data.find(bytes([IAC, SE]), i)
                    i = j + 2 if j != -1 else len(data)
                elif cmd == IAC:
                    out.append(IAC)
                    i += 2
                else:
                    i += 2
                continue
            out.append(b)
            i += 1
        return bytes(out)

    def send(self, text):
        self.s.sendall(text.encode() + b"\r")

    def expect(self, timeout):
        """Wait until the buffer ends in a known pattern. Returns (name or None, text)."""
        end = time.time() + timeout
        while time.time() < end:
            chunk = self._read()
            if chunk:
                self.buf += chunk
            for name, rx in PATS:
                m = rx.search(self.buf)
                if m:
                    if name == "prompt":
                        self.prompt = m.group(1).decode()
                    text = self.buf.decode(errors="replace")
                    self.buf = b""
                    return name, text
        text = self.buf.decode(errors="replace")
        self.buf = b""
        return None, text

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


def drain(con, log, secs=1.5):
    """Read and discard anything still arriving (stray prompts)."""
    end = time.time() + secs
    while time.time() < end:
        log.write(con._read().decode(errors="replace"))
    con.buf = b""


def settle(con, log, wait=90, enable_pass=""):
    """Wake the console and leave it at a privileged prompt (Router#)."""
    con.send("")
    deadline = time.time() + wait
    while time.time() < deadline:
        name, text = con.expect(4)
        log.write(text)
        if name == "prompt":
            p = con.prompt
            if p.endswith(">"):
                con.send("enable")
                continue
            if "(" in p:
                con.send("end")
                continue
            drain(con, log)
            return p
        if name == "dialog":
            con.send("no")
        elif name in ("press", "confirm"):
            con.send("")
        elif name == "password":
            if enable_pass:
                con.send(enable_pass)
            else:
                raise RuntimeError("device asks for the enable password: use --enable-pass")
        elif name is None:
            con.send("")
    raise TimeoutError("no prompt from the device (is the node started and booted?)")


def run(con, line, log, timeout=20):
    """Send one line, answer side prompts, return everything until the next prompt."""
    con.buf = b""
    con.send(line)
    out = ""
    end = time.time() + timeout
    key_a, key_b = line[:10], line[-10:]
    while time.time() < end:
        name, text = con.expect(max(1, end - time.time()))
        out += text
        log.write(text)
        if name == "prompt":
            # a prompt only counts after the device echoed our line; older
            # prompts (from extra Enter presses) are skipped
            if not line or key_a in out or key_b in out:
                return out
        if name == "more":
            con.s.sendall(b" ")
        elif name in ("confirm", "press"):
            con.send("")
        elif name == "dialog":
            con.send("no")
        elif name == "password":
            raise RuntimeError("device asks for a password")
    raise TimeoutError("timeout waiting for the prompt after: " + line)


def recover(con, log):
    """After a stall: wake the console and wait until the device answers again."""
    deadline = time.time() + 60
    con.send("")
    while time.time() < deadline:
        name, text = con.expect(10)
        log.write(text)
        if name == "prompt":
            drain(con, log, 1)
            return
        if name in ("confirm", "press"):
            con.send("")
        elif name is None:
            con.send("")
    raise TimeoutError("device stopped answering (CPU overloaded? set Idle-PC)")


def send_with_retry(con, cmd, log, timeout, retries):
    """Send one command; if the device stalls, wake it and send the same command again."""
    for attempt in range(retries + 1):
        try:
            return run(con, cmd, log, timeout)
        except TimeoutError:
            if attempt == retries:
                raise
            log.write("\n[no answer, retry %d: %s]\n" % (attempt + 1, cmd))
            recover(con, log)


def push(dev, cmds, host, port, log, timeout=60, retries=2, delay=0.0, enable_pass=""):
    """Send all commands to one device. Returns (errors, saved_ok, hostname)."""
    log.write("\n\n######## %s (%s:%s) ########\n" % (dev, host, port))
    con = Console(host, port)
    errors, saved = [], False
    try:
        settle(con, log, enable_pass=enable_pass)
        for cmd in ("terminal length 0", "terminal width 512"):
            try:  # cosmetic settings: never abort the device because of them
                send_with_retry(con, cmd, log, timeout, retries)
            except TimeoutError:
                log.write("\n[skipped %s: no answer]\n" % cmd)
        for cmd in cmds:
            is_save = cmd.lower() in SAVE_CMDS
            out = send_with_retry(con, cmd, log, 120 if is_save else timeout, retries)
            if delay:
                time.sleep(delay)
            for m in ERR.finditer(out):
                if not BENIGN.search(m.group(0)):
                    errors.append((cmd, m.group(0).strip()))
                    break
            if is_save and "[OK]" in out:
                saved = True
        out = run(con, "show startup-config | include hostname", log, 30)
        m = re.search(r"^hostname (\S+)", out, re.M)
        return errors, saved, (m.group(1) if m else None)
    finally:
        con.close()


RULE = re.compile(r"^=+\s*$")


def parse(paths):
    """Return {device: [commands]} from the step files."""
    devs = {}
    for path in paths:
        lines = open(path, encoding="utf-8").read().splitlines()
        sections, name, sec, i = [], None, [], 0
        while i < len(lines):
            if (RULE.match(lines[i]) and i + 2 < len(lines)
                    and lines[i + 1].strip() and RULE.match(lines[i + 2])):
                if name:
                    sections.append((name, sec))
                name, sec, i = lines[i + 1].split()[0], [], i + 3
                continue
            sec.append(lines[i])
            i += 1
        if name:
            sections.append((name, sec))
        for name, sec in sections:
            cmds, started = [], False
            for line in sec:
                t = line.strip()
                if not started:
                    if t in ("enable", "configure terminal"):
                        started = True
                    else:
                        continue
                if not t or t.startswith("---") or t.startswith("!"):
                    continue
                cmds.append(t)
            if cmds:
                devs.setdefault(name, []).extend(cmds)
    return devs


def api(server, path, user, password):
    req = urllib.request.Request(server.rstrip("/") + path)
    if user:
        token = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
        req.add_header("Authorization", "Basic " + token)
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


ORDER = ["HQ-EDGE", "HQ-CORE", "HQ-ACC1", "HQ-ACC2", "HQ-SRV-SW", "DMZ-SW", "RB-HUYE", "RB-HUYE-SW",
         "RB-RUBAVU", "RB-RUBAVU-SW", "DR-MUSANZE", "DR-SW", "ISP-A", "ISP-B", "TRANSIT"]
REDACT = [
    (re.compile(r"(crypto isakmp key )(?:\d+ )?\S+( address)", re.I), r"\1<REDACTED>\2"),
    (re.compile(r"^(enable secret )(?:\d+ )?\S+", re.I | re.M), r"\1<REDACTED>"),
    (re.compile(r"^(username \S+ .*?secret )(?:\d+ )?\S+", re.I | re.M), r"\1<REDACTED>"),
    (re.compile(r"^(\s*(?:enable )?password )(?:\d+ )?\S+", re.I | re.M), r"\1<REDACTED>"),
]
SYSLOG = re.compile(r"^\*?\.?[A-Z][a-z]{2}\s+\d+\s+[\d:.]+.*%[A-Z0-9_]+-\d-")
PROMPT_LINE = re.compile(r"^[\w\-\.]+(\([^)]*\))?[>#]\s*$")


def clean_config(out, redact=True):
    """Turn the console output of 'show running-config' into a clean config text."""
    lines = [l for l in out.replace("\r", "").split("\n") if not SYSLOG.match(l)]
    for i, l in enumerate(lines):
        if l.startswith("Building configuration") or l.startswith("Current configuration"):
            lines = lines[i:]
            break
    while lines and (not lines[-1].strip() or PROMPT_LINE.match(lines[-1])):
        lines.pop()
    text = "\n".join(lines) + "\n"
    if redact:
        for rx, rep in REDACT:
            text = rx.sub(rep, text)
    return text


def backup(args):
    """Save 'show running-config' of every router and switch of the project."""
    projects = api(args.server, "/v2/projects", args.user, args.password)
    match = [p for p in projects if p["name"].lower() == (args.project or "").lower()]
    if not match:
        sys.exit("Project not found (use --project). Available: " + ", ".join(p["name"] for p in projects))
    nodes = {n["name"]: n for n in api(
        args.server, "/v2/projects/%s/nodes" % match[0]["project_id"], args.user, args.password)
        if n.get("node_type") in ("iou", "dynamips")}
    names = sorted(nodes, key=lambda d: (ORDER.index(d) if d in ORDER else len(ORDER), d))
    if args.only:
        wanted = {x.strip() for x in args.only.split(",")}
        names = [d for d in names if d in wanted]
    os.makedirs(args.backup, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M")
    combined = ["! RwandaTrust Bank - running configurations", "! Collected %s from project '%s'" % (stamp, match[0]["name"]),
                "! Devices: " + ", ".join(names),
                "! Secrets (enable secret, user secrets, IPsec pre-shared keys) are %s." %
                ("replaced by <REDACTED>" if not args.no_redact else "NOT redacted"), ""]
    results = []
    logname = "backup_log_%s.txt" % time.strftime("%Y%m%d_%H%M%S")
    with open(logname, "w", encoding="utf-8") as log:
        for dev in names:
            n = nodes[dev]
            if n.get("status") != "started":
                print("SKIP %-14s node is not started" % dev)
                results.append((dev, "SKIPPED"))
                continue
            host = n.get("console_host") or ""
            if host in ("", "0.0.0.0", "::"):
                host = urllib.parse.urlparse(args.server).hostname
            print("-> %-14s" % dev, end=" ", flush=True)
            try:
                con = Console(host, n["console"])
                try:
                    settle(con, log, enable_pass=args.enable_pass)
                    for c in ("terminal length 0", "terminal width 512"):
                        try:
                            send_with_retry(con, c, log, args.timeout, args.retries)
                        except TimeoutError:
                            pass
                    out = send_with_retry(con, "show running-config", log, max(args.timeout, 120), args.retries)
                finally:
                    con.close()
                cfg = clean_config(out, not args.no_redact)
                with open(os.path.join(args.backup, dev + ".cfg"), "w", encoding="utf-8") as f:
                    f.write(cfg)
                combined += ["!", "!" + "=" * 70, "! DEVICE: " + dev, "!" + "=" * 70, cfg]
                print("OK (%d lines)" % cfg.count("\n"))
                results.append((dev, "OK"))
            except Exception as e:
                print("FAILED: %s" % e)
                results.append((dev, "FAILED"))
    allfile = os.path.join(args.backup, "all-running-configs.txt")
    with open(allfile, "w", encoding="utf-8") as f:
        f.write("\n".join(combined))
    ok = sum(1 for _, r in results if r == "OK")
    print("\n%d of %d devices saved in the folder '%s' (one .cfg per device and %s)" %
          (ok, len(results), args.backup, "all-running-configs.txt"))
    for dev, r in results:
        if r != "OK":
            print("   %s: %s" % (dev, r))
    print("Console transcript: " + logname)


def main():
    ap = argparse.ArgumentParser(description="Push bank config files into GNS3 nodes.")
    ap.add_argument("files", nargs="*", help="step files, applied in the order given")
    ap.add_argument("--project", help="GNS3 project name (exactly as shown in the title bar)")
    ap.add_argument("--server", default="http://127.0.0.1:3080", help="GNS3 server URL")
    ap.add_argument("--user")
    ap.add_argument("--password", default="")
    ap.add_argument("--only", help="comma-separated device names")
    ap.add_argument("--dry-run", action="store_true", help="only show what would be sent")
    ap.add_argument("--show", action="store_true", help="with --dry-run, print every command")
    ap.add_argument("--backup", metavar="FOLDER", help="save every router and switch running-config into FOLDER (no step files needed)")
    ap.add_argument("--no-redact", action="store_true", help="with --backup: keep secrets and pre-shared keys unredacted")
    ap.add_argument("--yes", action="store_true", help="do not ask before sending")
    ap.add_argument("--timeout", type=int, default=60, help="seconds to wait per command (default 60)")
    ap.add_argument("--retries", type=int, default=2, help="retries after a stall (default 2)")
    ap.add_argument("--enable-pass", default="", help="enable secret of the devices (needed after hardening)")
    ap.add_argument("--delay", type=float, default=0.0, help="pause in seconds after each command")
    args = ap.parse_args()

    if args.backup:
        return backup(args)
    if not args.files:
        ap.error("give at least one step file, or use --backup FOLDER")
    devs = parse(args.files)
    if args.only:
        wanted = {x.strip() for x in args.only.split(",")}
        devs = {k: v for k, v in devs.items() if k in wanted}
    if not devs:
        sys.exit("No device sections found (check the file names and --only).")

    if args.dry_run:
        for dev, cmds in devs.items():
            print("%-14s %3d commands" % (dev, len(cmds)))
            if args.show:
                print("    " + "\n    ".join(cmds))
        return

    if not args.project:
        sys.exit("--project is required (the project name in the GNS3 title bar).")
    projects = api(args.server, "/v2/projects", args.user, args.password)
    match = [p for p in projects if p["name"].lower() == args.project.lower()]
    if not match:
        sys.exit("Project not found. Available: " + ", ".join(p["name"] for p in projects))
    if match[0].get("status") != "opened":
        sys.exit("Open the project in GNS3 first.")
    nodes = {n["name"]: n for n in api(
        args.server, "/v2/projects/%s/nodes" % match[0]["project_id"], args.user, args.password)}

    todo = []
    for dev, cmds in devs.items():
        n = nodes.get(dev)
        if not n:
            print("SKIP %-14s not found in the project" % dev)
        elif n.get("status") != "started":
            print("SKIP %-14s node is not started" % dev)
        else:
            host = n.get("console_host") or ""
            if host in ("", "0.0.0.0", "::"):
                host = urllib.parse.urlparse(args.server).hostname
            todo.append((dev, cmds, host, n["console"]))
    if not todo:
        sys.exit("Nothing to do.")
    print("Will configure: " + ", ".join(t[0] for t in todo))
    if not args.yes and input("Continue? [y/N] ").lower() != "y":
        sys.exit("Cancelled.")

    logname = "push_log_%s.txt" % time.strftime("%Y%m%d_%H%M%S")
    results = []
    with open(logname, "w", encoding="utf-8") as log:
        for dev, cmds, host, port in todo:
            print("-> %-14s %3d commands ..." % (dev, len(cmds)), end=" ", flush=True)
            try:
                errors, saved, hn = push(dev, cmds, host, port, log,
                                         args.timeout, args.retries, args.delay,
                                         args.enable_pass)
                status = "OK" if (not errors and saved and hn == dev) else "CHECK"
                print(status)
                results.append((dev, status, errors, saved, hn))
            except Exception as e:
                print("FAILED: %s" % e)
                results.append((dev, "FAILED", [("-", str(e))], False, None))

    print("\n%-14s %-7s %-6s %s" % ("DEVICE", "RESULT", "SAVED", "STARTUP HOSTNAME"))
    for dev, status, errors, saved, hn in results:
        print("%-14s %-7s %-6s %s" % (dev, status, "yes" if saved else "NO", hn))
        for cmd, err in errors:
            print("     device said: %r -> %s" % (cmd, err))
    print("\nFull console transcript: " + logname)


if __name__ == "__main__":
    main()
