#!/usr/bin/env python3
"""Read the current Pi 5 boot AFTER the first picture. No installs or config changes.

    sudo /usr/bin/python3 -I -B pi5_boot.py cluster.service

Optional instrumentation in the app, with stdout collected by journald:
    import time
    def mark(name):
        print("BOOTMARK", name, time.monotonic_ns(), flush=True)
    # Call mark("python") near entry, mark("ready") when display access works,
    # mark("frame") after the first complete copy, mark("live") on valid data.
    # Other one-word labels work too. Each label's first occurrence is shown.

For one diagnostic boot only, if ftrace is available, append these two tokens
to the existing single line in /boot/firmware/cmdline.txt, then remove them:
    trace_clock=mono trace_event=module:module_load
This tool does not enable tracing. A module_load event precedes the module's
init function. It cannot prove the device has successfully bound.

To process saved text on another machine use --logs DIRECTORY. Files are optional:
    vclog.txt    sudo vclog --msg
    dmesg.txt    sudo dmesg --color=never --time-format=raw
    units.txt    systemctl show <units...> -p Id -p ExecMainStartTimestampMonotonic
                 -p ExecMainExitTimestampMonotonic -p NRestarts
    app.txt      journalctl -b -u cluster.service -o cat
    trace.txt    /sys/kernel/tracing/trace from a boot using trace_clock=mono
Firmware and Linux clocks are listed separately. Measure physical visibility
externally. A late restart can change the service manager's current timestamps.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin:/opt/vc/bin", "LC_ALL": "C",
       "SYSTEMD_COLORS": "0", "SYSTEMD_PAGER": "cat"}
SERVICES = ("systemd-fsck-root.service", "systemd-remount-fs.service",
            "systemd-modules-load.service")
MODS = ("i2c_brcmstb", "vc4", "v3d", "drm", "drm_kms_helper", "snd_soc_hdmi_codec")
CMD_PROPS = ("Id", "ExecMainStartTimestampMonotonic", "ExecMainExitTimestampMonotonic",
             "NRestarts", "LoadState")


def run(*cmd):
    try:
        p = subprocess.run(cmd, env=ENV, capture_output=True, timeout=12,
                           text=True, errors="replace", stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout if p.returncode == 0 else ""


def read(path, limit=8 << 20):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read(limit).strip()
    except OSError:
        return ""


def collect(unit):
    result = {"vclog": run("vclog", "--msg"),
              "dmesg": run("dmesg", "--color=never", "--time-format=raw"),
              "app": "", "units": "", "trace": ""}
    if not result["dmesg"]:
        result["dmesg"] = run("journalctl", "--no-pager", "-b", "-k", "-o", "short-monotonic")
    for service in (*SERVICES, unit):
        if service:
            properties = run("systemctl", "--no-pager", "show", "-p", ",".join(CMD_PROPS),
                             "--", service)
            result["units"] += properties.strip() + "\n\n"
    if unit:
        result["app"] = run("journalctl", "--no-pager", "-b", "-o", "cat", "-u", unit,
                            "--grep=^BOOTMARK[ ]")
    for folder in (Path("/sys/kernel/tracing"), Path("/sys/kernel/debug/tracing")):
        if "[mono]" in read(folder / "trace_clock") and read(folder / "events/module/module_load/enable") == "1":
            result["trace"] = read(folder / "trace")
            break
    return result


def display_state():
    print("System   Linux", os.uname().release)
    version = run("vcgencmd", "bootloader_version").strip().splitlines()
    print("EEPROM  ", version[0] if version else "version unavailable")
    print("Root    ", run("findmnt", "-n", "-o", "FSTYPE,OPTIONS", "--target", "/").strip() or "unknown")
    print("Modules ", " ".join(x for x in MODS if (Path("/sys/module") / x).is_dir())
          or "none detected")
    print("Current framebuffer and connector state (after boot)")
    for p in sorted(Path("/sys/class/graphics").glob("fb[0-9]*")):
        print(" ", p.name, *(read(p / x) or "?" for x in ("name", "virtual_size", "bits_per_pixel", "stride")),
              "(virtual pixels, bpp, stride in bytes)")
    for p in sorted(Path("/sys/class/drm").glob("card*-HDMI-A-*")):
        print(" ", p.name, read(p / "status") or "?", read(p / "enabled") or "?")


def firmware(log):
    print("\nFirmware  | seconds on firmware clock")
    rows = []
    for line in log.splitlines():
        # vclog formats milliseconds.microseconds, e.g. 005912.408 = 5.912408 s.
        m = re.match(r"^\s*(\d+)\.(\d{3}):\s*(.*)", line)
        if m:
            rows.append((int(m[1]) * 1000 + int(m[2]), m[3]))
    if not rows:
        print("  No timestamped vclog records. Check privileges and vclog availability.")
        return
    first = rows[0][0]
    print(f"  {first/1e6:9.6f}  first available record. Earlier stages are unresolved.")
    early = sum(1 for t, _ in rows if 0 <= t - first < 1000)
    if early > 1:
        print(f"  {early} records in the first logged millisecond. They may be buffered.")
    print("  Embedded STC values, where present, use the firmware timer.")
    labels = [
        (r"\bPCI2 init", "RP1 PCIe init message"), (r"\bRP1_CHIP_INFO", "RP1 chip info"),
        (r"\bBOOTSYS\b", "BOOTSYS"), (r"\bBOOTLOADER release", "bootloader"),
        (r"\bBoot mode:", "boot mode"), (r"\bSD(?:HOST|CARD)\b", "SD"),
        (r"Restart logging", "firmware logging restart"),
        (r"\b(?:Select resolution HDMI[01]|FB[01] disp[^\r\n]*)", "display"),
        (r"kernel(?:8|_2712)?\.img\b", "kernel file"),
        (r"\bdtb_file\b", "board device tree"), (r"Loaded overlay 'vc4", "VC4 overlay"),
        (r"Device tree loaded", "device tree loaded"), (r"Starting OS", "Starting OS")]
    for t, msg in rows:
        stc = re.search(r"\bstc\s+(\d+)\b", msg, re.I)
        if stc:
            print(f"  {t/1e6:9.6f}  embedded STC {int(stc[1])/1e6:.6f} s")
        for pattern, label in labels:
            m = re.search(pattern, msg, re.I)
            if m:
                if label == "display":
                    label = m[0].split(" base ")[0][:80]
                if label == "Starting OS":
                    ms = re.search(r"Starting OS\s+(\d+)\s*ms", msg, re.I)
                    if ms:
                        label += f" ({ms[1]} ms reported)"
                print(f"  {t/1e6:9.6f}  {label}")
                break
        if re.search(r"Starting OS", msg, re.I):
            print(f"  Elapsed from first record to Starting OS   {(t-first)/1e6:.6f} s")
            break
    else:
        print("  No Starting OS record. Firmware log may be incomplete.")


def linux(data, unit):
    times = {}

    def add(key, t):
        times[key] = min(t, times.get(key, t))

    patterns = [
        (r"mmcblk0: mmc", "SD block device"),
        (r"VFS: Mounted root", "root mounted"),
        (r"Run /\S+ as init process", "kernel starts init"),
        (r"simplefb registered|fb\d+: .*simpledrm", "firmware-backed fb registered"),
        (r"vc4-drm.*bound .*\.hdmi\b", "first HDMI component bound"),
        (r"Initialized vc4\b", "VC4 DRM registered"),
        (r"fb\d+: vc4drmfb\b", "VC4 fbdev registered"),
        (r"(?:vc4|drm).*?(?:EDID.*(?:fail|invalid|timeout)|failed to get ddc)", "first EDID/DDC warning")]
    for line in data.get("dmesg", "").splitlines():
        m = re.match(r"^\s*\[\s*(\d+\.\d+)\]\s*(.*)", line)
        if m:
            for pattern, name in patterns:
                if re.search(pattern, m[2], re.I):
                    add(name, float(m[1]))
    for m in re.finditer(r"(\d+\.\d+):\s+module_load:\s+([\w-]+)", data.get("trace", "")):
        name = m[2].replace("-", "_")
        if name in MODS:
            add("module_load " + name, float(m[1]))
    for block in re.split(r"\n\s*\n", data.get("units", "").strip()):
        fields = dict(x.split("=", 1) for x in block.splitlines() if "=" in x)
        name = fields.get("Id")
        if not name or name not in (*SERVICES, unit):
            continue
        if fields.get("LoadState") == "not-found":
            print(f"  {name} was not found.")
            continue
        if fields.get("NRestarts", "0") != "0":
            print(f"  {name} restarted. Its manager times may be for a later invocation.")
        for event, label in (("Start", "start"), ("Exit", "exit")):
            value = fields.get(f"ExecMain{event}TimestampMonotonic", "")
            if value.isdigit() and int(value):
                add(name + " " + label, int(value) / 1e6)
    for m in re.finditer(r"\bBOOTMARK\s+([A-Za-z0-9_.-]+)\s+(\d+)\b", data.get("app", "")):
        add("app " + m[1], int(m[2]) / 1e9)
    print("\nLinux     | seconds since kernel start, first matching events")
    for key, t in sorted(times.items(), key=lambda item: item[1]):
        print(f"  {t:9.6f}  {key}")
    if not times:
        print("  No matching Linux events.")
    if not any(k.startswith("module_load ") for k in times):
        print("  No matching module trace. Load order is unknown. See --help.")
    if unit and "app frame" not in times:
        print("  No app frame marker in the journal. See --help for BOOTMARK.")
    print("\nIntervals | same-boot differences, visibility measured separately")
    pairs = [("module_load vc4", "module_load i2c_brcmstb"),
             ("module_load i2c_brcmstb", "first HDMI component bound"),
             ("first HDMI component bound", "VC4 fbdev registered"),
             ("VC4 fbdev registered", unit + " start" if unit else ""),
             ("systemd-remount-fs.service exit", unit + " start" if unit else ""),
             (unit + " start" if unit else "", "app python"),
             ("app python", "app frame"), ("app ready", "app frame"),
             ("app frame", "app live")]
    pairs += [(unit + " start", "app frame")] if unit else []
    for a, b in pairs:
        if a in times and b in times:
            print(f"  {(times[b]-times[a])*1000:+9.2f} ms  {a} -> {b}")
    print("  A negative interval means reversed order. Overlapping intervals cannot be added.")
    return times


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("unit", nargs="?", help="actual service name, e.g. cluster.service")
    parser.add_argument("--logs", type=Path, help="offline directory of saved text logs")
    args = parser.parse_args()
    unit = args.unit
    if unit and not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@:-]*\.service", unit):
        parser.error("Pass one plain .service name")
    if args.logs:
        if not args.logs.is_dir():
            parser.error("No such log directory")
        data = {n: read(args.logs / (n + ".txt")) for n in ("dmesg", "vclog", "app", "units", "trace")}
        print("Offline analysis. Use files from one boot and a monotonic trace clock.")
    else:
        if os.geteuid():
            print("Some logs may require sudo.", file=sys.stderr)
        display_state()
        data = collect(unit)
    firmware(data["vclog"])
    linux(data, unit)


if __name__ == "__main__":
    main()
