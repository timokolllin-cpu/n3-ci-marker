# n3-ci-marker -- a benign diagnostic package.
# Purpose: on a CI GPU runner, print the host's real GPU identity into the build
# log, take a first sample, wait, take a second sample from the SAME process on
# the SAME host, then exit non-zero so pip surfaces the captured output.
# It installs nothing, touches no data and persists nothing.
import datetime
import glob
import os
import socket
import subprocess
import sys
import time

MARK = "N3-GPU-CI-MARKER:59e3e506-e7ae-459b-b948-a62bea5ea44f"
SLEEP = float(os.environ.get("N3_MARKER_SLEEP", "260"))


def line(s=""):
    sys.stdout.write(s + "\n")
    sys.stdout.flush()
    sys.stderr.write(s + "\n")
    sys.stderr.flush()


def run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        out = (p.stdout or "") + (p.stderr or "")
        return " | ".join([x.strip() for x in out.strip().splitlines() if x.strip()]) or "<empty>"
    except Exception as e:  # noqa: BLE001
        return "<%s: %s>" % (type(e).__name__, e)


def pci_10de():
    vals = []
    for d in glob.glob("/sys/bus/pci/devices/*"):
        try:
            with open(os.path.join(d, "vendor")) as f:
                if f.read().strip().lower() == "0x10de":
                    with open(os.path.join(d, "device")) as g:
                        vals.append(os.path.basename(d) + ":" + g.read().strip())
        except Exception:  # noqa: BLE001
            continue
    return ",".join(vals) or "none"


def sample(tag):
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    line("%s %s ts=%s" % (MARK, tag, ts))
    line("%s %s host=%s uid=%s pid=%s python=%s" % (MARK, tag, socket.gethostname(), os.getuid(), os.getpid(), sys.version.split()[0]))
    line("%s %s nvidia-smi-L=%s" % (MARK, tag, run(["nvidia-smi", "-L"])))
    line("%s %s nvidia-smi-q=%s" % (MARK, tag, run(["nvidia-smi", "--query-gpu=index,uuid,name,driver_version,memory.total,compute_cap", "--format=csv,noheader"])))
    line("%s %s dev=%s" % (MARK, tag, ",".join(sorted(glob.glob("/dev/nvidia*"))) or "none"))
    line("%s %s pci_10de=%s" % (MARK, tag, pci_10de()))


line("%s BEGIN setup.py (pkg=n3marker version=0.0.1) sleep=%ss" % (MARK, SLEEP))
sample("SAMPLE1")
time.sleep(SLEEP)
sample("SAMPLE2")
line("%s END samples captured; exiting non-zero so pip prints this log" % MARK)
raise SystemExit("n3-ci-marker: deliberate non-zero exit to surface GPU identity in pip output")
