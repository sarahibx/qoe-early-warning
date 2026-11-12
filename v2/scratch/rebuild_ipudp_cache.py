"""Rebuild the downlink IP/UDP feature cache for one label mode with the stable-sort load_packets (task 6).
Usage (from v2/): python scratch/rebuild_ipudp_cache.py <received|decoded> <cache>
"""
import sys
import time

sys.path.insert(0, ".")
import qoe_common as Q  # noqa: E402

label, cache = sys.argv[1], sys.argv[2]
Q.set_protocol(label=label, setting="ipudp")
man = Q.read_manifest("../manifest.csv")
man = man[man.dataset == "in_lab"].reset_index(drop=True)
t = time.time()
calls, fails = Q.load_all(man, cache, variant="down", setting="ipudp")
print(f"{label}: {len(calls)} calls, {len(fails)} failures in {time.time() - t:.0f} s ->",
      Q.cache_dir_for(cache, "down", Q.label_mode(), "ipudp"))
for f in fails:
    print("  fail", f[0], f[1][:80])
