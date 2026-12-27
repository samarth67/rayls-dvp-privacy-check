#!/usr/bin/env python3
"""dvp_privacy_check.py  v1.0
Read-only check of Rayls' open-source DvP (delivery vs payment) contracts.
Question it helps answer: when two institutions swap a tokenised asset for payment,
which fields are public in the contract events and does settlement happen in one call?

What it does (nothing is sent anywhere, no key, no wallet):
 1. Downloads 6 Solidity files from github.com/raylsnetwork/rayls-sovereign-contracts at ONE pinned
    commit and records the SHA-256 of every file.
 2. Lists every event and sorts each parameter into: opaque (commitment, nullifier, cipher...),
    identifier, address, or plain amount-like.
 3. Reads Dvp.sol and checks the order of calls inside initiateSwap, completeSwap and the
    settlement helper (static reading, nothing is executed).
 4. Optional: one read of the Rayls Public Chain at a pinned block to show that an ordinary
    ERC-20 balance is readable by anyone (eth_call balanceOf, no transaction).
Usage:  python dvp_privacy_check.py --out run1.json
        python dvp_privacy_check.py --block <N> --out run2.json     (replay on the same block)
"""
import argparse, hashlib, json, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

SHA = "ed8863885c8ed5d5d317d47a34c063907192687a"
BASE = f"https://raw.githubusercontent.com/raylsnetwork/rayls-sovereign-contracts/{SHA}/src/rayls-protocol/"
FILES = {
    "DvpTeleport.sol":      "Enygma/Enygma-DVP/DvpTeleport.sol",
    "IDvp.sol":             "interfaces/IDvp.sol",
    "IEnygmaCoinVault.sol": "interfaces/IEnygmaCoinVault.sol",
    "Dvp.sol":              "Enygma/Enygma-DVP/Dvp.sol",
    "EnygmaPNEvents.sol":   "Enygma/Enygma-Payments/EnygmaPNEvents.sol",
}
HUB_FILES = ["DvpTeleport.sol", "IDvp.sol", "IEnygmaCoinVault.sol"]
RPC = "https://mainnet-rpc.rayls.com/"
EXP = "https://explorer.rayls.com"
USDCE = "0x9001dbe4D68d36ab87923a2a9dfb0c745fd25001"

def get(url, tries=4, binary=False):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dvp-privacy-check/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
                return data if binary else data.decode("utf-8")
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(2 * (i + 1))

def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)

def split_params(p):
    out, depth, cur = [], 0, ""
    for ch in p:
        if ch in "([": depth += 1
        if ch in ")]": depth -= 1
        if ch == "," and depth == 0: out.append(cur.strip()); cur = ""
        else: cur += ch
    if cur.strip(): out.append(cur.strip())
    return out

OPAQUE = re.compile(r"commit|nullif|cipher|ctxt|encrypt|tag|proof|publickey|passphrase|hash|message|salt", re.I)
AMOUNT = re.compile(r"amount|value|bid|balance|supply", re.I)
def classify(name, typ):
    if AMOUNT.search(name): return "amount-like"
    if OPAQUE.search(name) or OPAQUE.search(typ): return "opaque"
    if typ.startswith("address"): return "address"
    return "identifier"

def events_of(src):
    src = strip_comments(src); res = []
    for m in re.finditer(r"\bevent\s+(\w+)\s*\((.*?)\)\s*;", src, flags=re.S):
        params = []
        for p in split_params(re.sub(r"\s+", " ", m.group(2))):
            toks = p.replace("indexed", " ").split()
            if len(toks) < 2: toks = toks + ["(unnamed)"]
            typ, name = toks[0], toks[-1]
            params.append({"type": typ, "name": name, "indexed": "indexed" in p, "class": classify(name, typ)})
        res.append({"event": m.group(1), "params": params})
    return res

def body(src, fname):
    m = re.search(r"function\s+" + fname + r"\s*\(", src)
    if not m: return None
    i = src.index("{", m.end()); d = 0
    for j in range(i, len(src)):
        if src[j] == "{": d += 1
        elif src[j] == "}":
            d -= 1
            if d == 0: return src[i:j + 1]

def calls(b, names):
    pos = {}
    for n in names:
        idx = [m.start() for m in re.finditer(n, b)]
        pos[n] = idx
    return pos

def rpc(method, params):
    req = urllib.request.Request(RPC, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "dvp-privacy-check/1.0"})
    for i in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())["result"]
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            raise

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="run.json"); ap.add_argument("--block", type=int)
    a = ap.parse_args()
    out = {"script": "dvp_privacy_check.py", "version": "1.0", "commit": SHA,
           "started_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")}
    print("Read-only. No transaction is sent, no key is needed.")
    print("Started", out["started_utc"], "UTC\n")
    print("STEP 1  Download 5 files at one pinned commit")
    print("  commit:", SHA)
    # locate EnygmaPNEvents.sol by trying its known folder
    cands = ["Enygma/Enygma-Payments/EnygmaPNEvents.sol", "Enygma/EnygmaPNEvents.sol", "Enygma/Enygma-DVP/EnygmaPNEvents.sol",
             "Enygma/Enygma-Payments/events/EnygmaPNEvents.sol"]
    texts, hashes = {}, {}
    for k, path in FILES.items():
        paths = [path] if path else cands
        for p in paths:
            try:
                raw = get(BASE + p, binary=True)
            except Exception:
                continue
            texts[k] = raw.decode("utf-8"); hashes[k] = {"path": p, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            break
        if k in hashes: print(f"  {k:22} {hashes[k]['bytes']:>7} bytes  sha256 {hashes[k]['sha256'][:16]}...")
        else: print(f"  {k:22} NOT FOUND (path changed?)")
    out["files"] = hashes
    print("\nSTEP 2  Events: which fields are plain amounts?")
    evs = {k: events_of(t) for k, t in texts.items() if k != "Dvp.sol"}
    summary = {}
    for group, files in (("shared hub swap events", HUB_FILES), ("privacy node events", ["EnygmaPNEvents.sol"])):
        n = 0; amt = []
        for f in files:
            for e in evs.get(f, []):
                n += 1
                for p in e["params"]:
                    if p["class"] == "amount-like": amt.append(f"{f}:{e['event']}.{p['name']}")
        summary[group] = {"events": n, "amount_like_params": amt}
        print(f"  {group}: {n} events, {len(amt)} amount-like parameter(s)")
        for x in amt: print("     ", x)
    out["events"] = evs; out["event_summary"] = summary
    print("\n  Hub swap events and their parameters:")
    for f in ["DvpTeleport.sol"]:
        for e in evs.get(f, []):
            print("   ", e["event"] + "(" + ", ".join(f"{p['name']}[{p['class']}]" for p in e["params"]) + ")")
    print("\nSTEP 3  Dvp.sol: order of calls (static reading)")
    d = texts.get("Dvp.sol", ""); clean = strip_comments(d); chk = {}
    chk["try_catch_in_file"] = len(re.findall(r"\btry\b|\bcatch\b", clean))
    for fn, names in (("initiateSwap", ["checkReceiptConditions", "lockCoin", "emitSwapInitiated", "status = SwapStatus.Pending"]),
                      ("completeSwap", ["unlockCoin", "status = SwapStatus.Completed", "_settleOnGroupPair", "emitSwapCompleted"]),
                      ("_settleOnGroupPair", ["isMemberFromProofReceipt", "checkReceiptConditions", "insertCommitmentsFromReceipt", "nullifyFromReceipt", "emit Settled"])):
        b = body(clean, fn)
        if b is None: chk[fn] = None; print(f"  {fn}: not found"); continue
        pos = calls(b, names); order = sorted([(i, n) for n, ix in pos.items() for i in ix])
        chk[fn] = {"counts": {n: len(ix) for n, ix in pos.items()}, "order": [n for _, n in order]}
        print(f"  {fn}: " + " -> ".join(n for _, n in order))
    print("  try/catch blocks in Dvp.sol:", chk["try_catch_in_file"])
    out["dvp_calls"] = chk
    print("\nSTEP 4  Public Chain baseline: can anyone read an ordinary ERC-20 balance?")
    try:
        cid = int(rpc("eth_chainId", []), 16); head = int(rpc("eth_blockNumber", []), 16)
        pin = a.block or head - 10
        blk = rpc("eth_getBlockByNumber", [hex(pin), False]); print("  chainId", cid, " head", head, " pinned block", pin, " hash", blk["hash"])
        h = json.loads(get(EXP + f"/api/v2/tokens/{USDCE}/holders"))["items"][0]
        addr = h["address"]["hash"]
        data = "0x70a08231" + addr[2:].lower().rjust(64, "0")
        bal = int(rpc("eth_call", [{"to": USDCE, "data": data}, hex(pin)]), 16)
        print(f"  eth_call balanceOf({addr[:8]}...{addr[-4:]}) at block {pin} = {bal} raw units ({bal/1e6:.6f} USDC.e, 6 decimals)")
        print("  One call, no login, no permission.")
        out["public_chain"] = {"chainId": cid, "head": head, "block": pin, "hash": blk["hash"], "holder_short": addr[:8] + "..." + addr[-4:], "balance_raw": bal}
    except Exception as e:
        print("  step 4 skipped:", repr(e)); out["public_chain"] = {"error": repr(e)}
    json.dump(out, open(a.out, "w"), indent=1)
    print("\nSaved", a.out)

if __name__ == "__main__":
    main()
