"""Build (or complete) the downlink feature cache for one label mode and one setting.
Usage (from v2/): python scratch/rebuild_cache.py <received|decoded> <ipudp|rtp> <cache>
"""
import sys
import time

sys.path.insert(0, ".")
import qoe_common as Q  # noqa: E402

label, setting, cache = sys.argv[1], sys.argv[2], sys.argv[3]
Q.set_protocol(label=label, setting=setting)
man = Q.read_manifest("../manifest.csv")
man = man[man.dataset == "in_lab"].reset_index(drop=True)
t = time.time()
calls, fails = Q.load_all(man, cache, variant="down", setting=setting)
print(f"{label}/{setting}: {len(calls)} calls, {len(fails)} failures in {time.time() - t:.0f} s ->",
      Q.cache_dir_for(cache, "down", Q.label_mode(), setting))
for f in fails:
    print("  fail", f[0], f[1][:80])
