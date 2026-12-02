#!/usr/bin/env python3
"""token-approval-checker — list ERC-20 token approvals for an EVM wallet.

Read-only: it only queries public RPC data. It never asks for a private
key, seed phrase, wallet connection, or signature, and it never performs
a revoke — it only reports what is approved and how to revoke it.

Two discovery methods:
  1. Event scan — Approval events emitted by the wallet within a recent
     block window (default 10,000 blocks), found via eth_getLogs.
  2. Curated check — current allowances of widely used tokens against
     well-known protocol contracts, catching older approvals that fall
     outside the scanned window.

Usage:
    python checker.py --address 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045
    python checker.py --address <addr> --chain bsc --blocks 50000
    python checker.py --address <addr> --chain arbitrum --json out.json
    python checker.py --address <addr> --rpc https://my-node.example
"""

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from chains import APPROVAL_TOPIC0, CHAINS, MAX_UINT256
from rpc_client import RpcClient, RpcError

ALLOWANCE_SELECTOR = "0xdd62ed3e"   # allowance(address,address)
SYMBOL_SELECTOR = "0x95d89b41"      # symbol()
DECIMALS_SELECTOR = "0x313ce567"    # decimals()
ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")

# Approvals are usually set to type(uint256).max and then partially spent,
# leaving an allowance a little below the max. No real token supply comes
# close to 10^60 raw units, so anything at or above it is for practical
# purposes unlimited.
EFFECTIVELY_UNLIMITED = 10 ** 60


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def pad_topic(address):
    """Left-pad an address to a 32-byte topic."""
    return "0x" + "00" * 12 + address[2:].lower()


def encode_address_arg(address):
    return "00" * 12 + address[2:].lower()


def decode_uint256(data):
    if not data or data == "0x":
        return None
    try:
        return int(data, 16)
    except ValueError:
        return None


def decode_symbol(data):
    """Decode symbol() which may return an ABI string or a bytes32."""
    if not data or data == "0x":
        return None
    try:
        raw = bytes.fromhex(data[2:])
    except ValueError:
        return None
    if len(raw) >= 64:
        length = int.from_bytes(raw[32:64], "big")
        if 0 < length <= 64 and len(raw) >= 64 + length:
            text = raw[64:64 + length].decode("utf-8", errors="replace")
            if text.strip() and all(32 <= ord(c) < 127 for c in text):
                return text.strip()
    if len(raw) == 32:
        text = raw.rstrip(b"\x00").decode("utf-8", errors="replace")
        if text.strip():
            return text.strip()
    return None


def decode_decimals(data):
    value = decode_uint256(data)
    if value is not None and 0 <= value <= 36:
        return value
    return None


def format_amount(raw, decimals):
    """Human-readable token amount from raw units."""
    if raw >= EFFECTIVELY_UNLIMITED:
        return "UNLIMITED"
    if decimals is None:
        decimals = 18
    whole = raw // (10 ** decimals)
    frac = raw % (10 ** decimals)
    if frac == 0:
        return f"{whole:,}"
    frac_str = f"{frac:0{decimals}d}".rstrip("0")
    return f"{whole:,}.{frac_str}"


def risk_for(allowance, spender_known):
    """(risk, reason) for a non-zero allowance."""
    if allowance >= EFFECTIVELY_UNLIMITED:
        if spender_known:
            return "MEDIUM", "unlimited allowance to a known protocol"
        return "HIGH", "UNLIMITED allowance to an unknown spender"
    if spender_known:
        return "LOW", "limited allowance to a known protocol"
    return "MEDIUM", "allowance to an unknown spender"


def scan_approval_logs(logs_client, owner, start_block, end_block, chunk):
    """Scan Approval events for `owner`; returns {(token, spender): block}.

    Adapts the chunk size down when an endpoint rejects the range
    (free public nodes typically cap eth_getLogs at 100 blocks).
    """
    owner_topic = pad_topic(owner)
    pairs = {}
    cursor = start_block
    total_chunks = max(1, (end_block - start_block) // chunk + 1)
    done = 0
    while cursor <= end_block:
        chunk_end = min(cursor + chunk - 1, end_block)
        try:
            logs = logs_client.get_logs(
                cursor, chunk_end, [APPROVAL_TOPIC0, owner_topic])
        except RpcError as exc:
            if exc.range_limit and chunk > exc.range_limit:
                chunk = max(exc.range_limit, 1)
                log(f"  [scan] range limit {exc.range_limit} blocks, "
                    f"retrying with chunk={chunk}")
                continue
            if chunk > 10:
                chunk = max(chunk // 2, 10)
                log(f"  [scan] chunk failed ({exc}), retrying with "
                    f"chunk={chunk}")
                continue
            raise
        for entry in logs or []:
            topics = entry.get("topics", [])
            if len(topics) < 3:
                continue
            token = entry.get("address", "").lower()
            spender = "0x" + topics[2][26:].lower()
            block = int(entry.get("blockNumber", "0x0"), 16)
            key = (token, spender)
            if key not in pairs or block > pairs[key]:
                pairs[key] = block
        done += 1
        if done % 25 == 0 or chunk_end == end_block:
            log(f"  [scan] {done}/{total_chunks} chunks, "
                f"{len(pairs)} approval pairs found so far")
        cursor = chunk_end + 1
    return pairs


def fetch_pair(rpc, token, spender, owner, known_name, curated_symbol):
    """Current allowance + token metadata for one (token, spender) pair."""
    try:
        data = rpc.eth_call(
            token, ALLOWANCE_SELECTOR
            + encode_address_arg(owner) + encode_address_arg(spender))
        allowance = decode_uint256(data)
    except RpcError:
        allowance = None
    symbol = curated_symbol
    decimals = None
    try:
        symbol = decode_symbol(
            rpc.eth_call(token, SYMBOL_SELECTOR)) or symbol
    except RpcError:
        pass
    try:
        decimals = decode_decimals(
            rpc.eth_call(token, DECIMALS_SELECTOR))
    except RpcError:
        pass
    return {
        "token": token,
        "spender": spender,
        "spender_name": known_name,
        "symbol": symbol or "UNKNOWN",
        "decimals": decimals,
        "allowance": allowance,
    }


def main():
    parser = argparse.ArgumentParser(
        description="List ERC-20 token approvals (allowances) for an "
                    "EVM wallet. Read-only; no keys, no signatures.")
    parser.add_argument("--address", required=True,
                        help="wallet address to inspect (0x...)")
    parser.add_argument("--chain", default="ethereum",
                        choices=sorted(CHAINS),
                        help="chain to inspect (default: ethereum)")
    parser.add_argument("--blocks", type=int, default=10000,
                        help="how many recent blocks to scan for Approval "
                             "events (default: 10000)")
    parser.add_argument("--chunk", type=int, default=None,
                        help="eth_getLogs block range per request "
                             "(default: chain default; adapts down on "
                             "range errors)")
    parser.add_argument("--rpc", default=None,
                        help="custom RPC endpoint, tried first for all calls")
    parser.add_argument("--logs-rpc", default=None,
                        help="custom RPC endpoint for the log scan")
    parser.add_argument("--skip-curated", action="store_true",
                        help="skip the curated token/spender allowance check")
    parser.add_argument("--workers", type=int, default=8,
                        help="parallel RPC workers (default: 8)")
    parser.add_argument("--json", default=None, metavar="FILE",
                        help="also write full results as JSON to FILE")
    args = parser.parse_args()

    if not ADDRESS_RE.match(args.address):
        parser.error("--address must be a 0x address (40 hex chars)")
    if args.blocks <= 0:
        parser.error("--blocks must be positive")
    owner = args.address.lower()
    cfg = CHAINS[args.chain]

    rpc_urls = ([args.rpc] if args.rpc else []) + cfg["rpcs"]
    logs_urls = ([args.logs_rpc] if args.logs_rpc else []) + cfg["logs_rpcs"]
    rpc = RpcClient(rpc_urls)
    logs_client = RpcClient(logs_urls)
    chunk = args.chunk or cfg["logs_chunk"]

    print(f"Token approval check — {cfg['name']} (chain {cfg['chain_id']})")
    print(f"Wallet: {owner}")
    print(f"Explorer: {cfg['explorer']}/address/{owner}")
    try:
        latest = rpc.block_number()
    except RpcError as exc:
        print(f"ERROR: could not reach any RPC endpoint: {exc}",
              file=sys.stderr)
        return 1
    start_block = max(latest - args.blocks, 0)
    approx_days = args.blocks * cfg["block_time_s"] / 86400
    print(f"Latest block: {latest} — scanning Approval events from "
          f"block {start_block} (~{approx_days:.1f} days back)")
    try:
        pairs = scan_approval_logs(
            logs_client, owner, start_block, latest, chunk)
    except RpcError as exc:
        print(f"ERROR: log scan failed: {exc}", file=sys.stderr)
        return 1
    print(f"Found {len(pairs)} distinct (token, spender) pairs in the "
          f"scanned window.")

    curated_symbols = {addr.lower(): name for name, addr in cfg["tokens"]}
    known_spenders = {addr.lower(): name
                      for name, addr in cfg["spenders"].items()}

    # Method 2: current allowances of curated tokens to known spenders.
    # Catches older approvals that predate the scanned window.
    if not args.skip_curated:
        print("Checking curated tokens against known spenders "
              f"({len(cfg['tokens'])} tokens x "
              f"{len(cfg['spenders'])} spenders)...")
        jobs = []
        for name, token in cfg["tokens"]:
            for spender_name, spender in cfg["spenders"].items():
                key = (token.lower(), spender.lower())
                if key not in pairs:
                    jobs.append((token.lower(), spender.lower()))
        found = 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            def _allow(job):
                token, spender = job
                try:
                    data = rpc.eth_call(
                        token, ALLOWANCE_SELECTOR
                        + encode_address_arg(owner)
                        + encode_address_arg(spender))
                    value = decode_uint256(data)
                except RpcError:
                    value = None
                return job, value
            for (token, spender), value in pool.map(_allow, jobs):
                if value:
                    pairs[(token, spender)] = None  # block unknown
                    found += 1
        print(f"Curated check added {found} older approvals.")

    if not pairs:
        print("\nNo non-zero approvals found. Either the wallet never "
              "approved any token, or every approval is older than the "
              "scanned window and outside the curated token list.")
        print("Increase --blocks, or pass --rpc for a node with a larger "
              "eth_getLogs range.")
        return 0

    print(f"Fetching current allowances for {len(pairs)} pairs...")
    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(fetch_pair, rpc, token, spender, owner,
                        known_spenders.get(spender),
                        curated_symbols.get(token))
            for (token, spender) in sorted(pairs)
        ]
        for fut in futures:
            row = fut.result()
            row["last_seen_block"] = pairs[(row["token"], row["spender"])]
            rows.append(row)

    live = [r for r in rows if r["allowance"]]
    revoked = [r for r in rows if r["allowance"] == 0]
    failed = [r for r in rows if r["allowance"] is None]
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    for row in live:
        row["risk"], row["reason"] = risk_for(
            row["allowance"], row["spender_name"] is not None)
    live.sort(key=lambda r: (order[r["risk"]], r["symbol"]))

    print()
    print(f"{'TOKEN':10} {'ALLOWANCE':>22}  {'RISK':6}  SPENDER")
    print("-" * 100)
    for row in live:
        spender = row["spender_name"] or row["spender"]
        amount = format_amount(row["allowance"], row["decimals"])
        print(f"{row['symbol'][:10]:10} {amount:>22}  {row['risk']:6}  "
              f"{spender}")
        print(f"{'':10} {'':>22}  {'':6}  {row['spender']}")
    print("-" * 100)
    n_high = sum(1 for r in live if r["risk"] == "HIGH")
    n_med = sum(1 for r in live if r["risk"] == "MEDIUM")
    n_low = sum(1 for r in live if r["risk"] == "LOW")
    print(f"\nLive approvals: {len(live)} "
          f"({n_high} HIGH, {n_med} MEDIUM, {n_low} LOW) | "
          f"revoked/zero: {len(revoked)} | unreadable: {len(failed)}")
    print("UNLIMITED includes max approvals partially spent (allowance "
          "within dust of 2^256-1).")
    if failed:
        print("Unreadable rows are usually NFT (ERC-721) approvals sharing "
              "the Approval event, or non-standard tokens — check them "
              "manually on the explorer.")
    if n_high:
        print("\n!! HIGH RISK: unlimited allowance to an unknown spender. "
              "That contract can move ALL of that token from this wallet. "
              "Revoke it unless you fully trust the contract.")
    print("\nHow to revoke (costs gas, never share keys or sign blindly):")
    print(f"  - revoke.cash — paste the wallet address, connect, revoke.")
    print(f"  - {cfg['explorer']}/tokenapprovalchecker"
          f"?search={owner}")
    print("  - Or revoke from your wallet's own approvals / connected-"
          "sites screen.")

    if args.json:
        payload = {
            "address": owner,
            "chain": args.chain,
            "chain_id": cfg["chain_id"],
            "scanned_from_block": start_block,
            "scanned_to_block": latest,
            "approvals": [
                {
                    "token": r["token"],
                    "symbol": r["symbol"],
                    "spender": r["spender"],
                    "spender_name": r["spender_name"],
                    "allowance_raw": r["allowance"],
                    "allowance": (None if r["allowance"] is None else
                                  format_amount(r["allowance"],
                                                r["decimals"])),
                    "risk": r.get("risk"),
                    "reason": r.get("reason"),
                    "last_seen_block": r["last_seen_block"],
                }
                for r in live
            ],
            "revoked_or_zero": len(revoked),
            "unreadable": len(failed),
        }
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        print(f"\nFull results written to {args.json}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(130)
