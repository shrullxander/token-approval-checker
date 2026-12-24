#!/usr/bin/env python3
"""token-approval-checker — list ERC-20 token approvals for an EVM wallet.

Read-only: it only queries public RPC data. It never asks for a private
key, seed phrase, wallet connection, or signature, and it never performs
a revoke — it only reports what is approved and how to revoke it.

Two discovery methods:
  1. Event scan — Approval and ApprovalForAll events emitted by the
     wallet within a recent block window (default 10,000 blocks), found
     via eth_getLogs. Approval covers ERC-20 allowances and ERC-721
     single-token approvals (tokenId shown); ApprovalForAll covers
     ERC-721 operator approvals (an operator can move every NFT of a
     collection, so these are treated as unlimited).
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

from chains import (APPROVAL_FOR_ALL_TOPIC0, APPROVAL_TOPIC0, CHAINS,
                    MAX_UINT256)
from rpc_client import RpcClient, RpcError

ALLOWANCE_SELECTOR = "0xdd62ed3e"   # allowance(address,address)
GET_APPROVED_SELECTOR = "0x081812fc"  # getApproved(uint256) — ERC-721
IS_APPROVED_FOR_ALL_SELECTOR = "0xe985e9c5"  # isApprovedForAll(address,address)
SYMBOL_SELECTOR = "0x95d89b41"      # symbol()
DECIMALS_SELECTOR = "0x313ce567"    # decimals()
# \Z, not $: $ also matches just before a trailing newline, so an
# address pasted with a trailing "\n" used to pass validation and
# then produce a 67-char topic / malformed calldata downstream
# instead of the clean "--address must be a 0x address" error.
ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}\Z")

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
    # A uint256 return is at most 32 bytes. A longer answer is a
    # fallback/proxy returning something else (the same garbage
    # allowance() answers the ERC-721 path guards against) —
    # int() used to happily parse e.g. 64 bytes of 0xff into a
    # value far above 2^256-1, which then reported as an
    # UNLIMITED allowance. Treat it as unreadable instead.
    if len(data) - 2 > 64:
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
        # ABI-encoded string: offset word (0x20), length word, then
        # the UTF-8 bytes. The length used to be capped at 64, so a
        # token with a longer symbol decoded as UNKNOWN even though
        # the chain returned a perfectly valid symbol; the offset word
        # is now checked too, so a 64+ byte non-string return is not
        # misread as a symbol.
        offset = int.from_bytes(raw[0:32], "big")
        length = int.from_bytes(raw[32:64], "big")
        if (offset == 32 and 0 < length <= 256
                and len(raw) >= 64 + length):
            text = raw[64:64 + length].decode("utf-8", errors="replace")
            if text.strip() and all(32 <= ord(c) < 127 for c in text):
                return text.strip()
    if len(raw) == 32:
        # bytes32 symbol (old tokens like MKR). This path used to
        # skip the printable-ASCII check the ABI-string path above
        # applies, so a token whose symbol() returned a bytes32
        # containing ESC/newline/DEL had those control bytes printed
        # verbatim into the report — ANSI escapes could recolour or
        # overwrite terminal lines and a newline could forge an
        # extra approval row (verified: a bytes32
        # "\x1b[31mEVIL\nFAKE ROW\x1b[0m" decoded and returned
        # as-is, while the same symbol ABI-encoded was rejected).
        # A symbol is untrusted contract output; apply the same
        # check so it falls back to the curated label / UNKNOWN.
        text = raw.rstrip(b"\x00").decode("utf-8", errors="replace")
        if text.strip() and all(32 <= ord(c) < 127 for c in text):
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


def amount_for_row(row):
    """Human-readable allowance for a live row (module-level so the
    JSON writer can be used from the no-approvals path too)."""
    if row["kind"] == "erc721":
        return f"NFT #{row['token_id']}"
    if row["kind"] == "erc721_operator":
        return "ALL NFTs"
    return format_amount(row["allowance"], row["decimals"])


def build_json_payload(owner, chain_key, chain_id, start_block, latest,
                       live, revoked_count, unreadable_count,
                       curated_unreadable_count=0):
    """Full JSON result payload (same shape whether or not any live
    approval was found)."""
    return {
        "address": owner,
        "chain": chain_key,
        "chain_id": chain_id,
        "scanned_from_block": start_block,
        "scanned_to_block": latest,
        "approvals": [
            {
                "token": r["token"],
                "symbol": r["symbol"],
                "spender": r["spender"],
                "spender_name": r["spender_name"],
                "kind": r["kind"],
                "token_id": r["token_id"],
                "allowance_raw": r["allowance"],
                "allowance": amount_for_row(r),
                "risk": r.get("risk"),
                "reason": r.get("reason"),
                "last_seen_block": r["last_seen_block"],
            }
            for r in live
        ],
        "revoked_or_zero": revoked_count,
        "unreadable": unreadable_count,
        "curated_unreadable": curated_unreadable_count,
    }


def risk_for(allowance, spender_known):
    """(risk, reason) for a non-zero allowance."""
    if allowance >= EFFECTIVELY_UNLIMITED:
        if spender_known:
            return "MEDIUM", "unlimited allowance to a known protocol"
        return "HIGH", "UNLIMITED allowance to an unknown spender"
    if spender_known:
        return "LOW", "limited allowance to a known protocol"
    return "MEDIUM", "allowance to an unknown spender"


def risk_for_nft(kind, spender_known):
    """(risk, reason) for a live ERC-721 approval.

    A single-token approval only puts one NFT at risk; an operator
    approval puts the whole collection at risk, so it is graded like
    an unlimited ERC-20 allowance.
    """
    if kind == "erc721_operator":
        if spender_known:
            return ("MEDIUM",
                    "operator approval to a known protocol — can move "
                    "all NFTs in this collection")
        return ("HIGH",
                "operator can move ALL NFTs in this collection")
    if spender_known:
        return "LOW", "approval for one NFT to a known protocol"
    return "MEDIUM", "approval for one NFT to an unknown spender"


def decode_address_word(data):
    """Decode a 32-byte ABI word holding an address, or None."""
    if not data or data == "0x":
        return None
    try:
        raw = bytes.fromhex(data[2:])
    except ValueError:
        return None
    if len(raw) != 32:
        return None
    if raw[:12] != b"\x00" * 12:
        return None
    return "0x" + raw[12:].hex()


def scan_approval_logs(logs_client, owner, start_block, end_block, chunk):
    """Scan Approval + ApprovalForAll events for `owner`.

    Returns (pairs, token_ids, operators, erc20_pairs):
      pairs:     {(token, spender): latest block} for Approval events.
                 The token may be ERC-20 or ERC-721; the caller tells
                 them apart by probing allowance() vs getApproved().
      token_ids: {(token, spender): {tokenId: latest block}} — every
                 tokenId seen in an ERC-721 (4-topic) Approval event
                 for that pair, so several NFT approvals to the same
                 address are not collapsed into one row.
      operators: {(token, operator): (latest block, approved bool)}
                 for ApprovalForAll events.
      erc20_pairs: {(token, spender)} — pairs that had at least one
                 3-topic Approval event (the ERC-20 layout: amount
                 in data, no tokenId topic). A pair with 4-topic
                 logs only is an ERC-721 approval, so the caller
                 must not report an allowance() answer for it as an
                 ERC-20 row — a fallback can answer allowance() with
                 0 or garbage for an NFT contract. A hybrid token
                 (ERC-404) shows both layouts for the same pair and
                 keeps its ERC-20 row.

    Adapts the chunk size down when an endpoint rejects the range
    (free public nodes typically cap eth_getLogs at 100 blocks).
    """
    owner_topic = pad_topic(owner)
    topics = [[APPROVAL_TOPIC0, APPROVAL_FOR_ALL_TOPIC0], owner_topic]
    pairs = {}
    token_ids = {}
    operators = {}
    erc20_pairs = set()
    cursor = start_block
    # BUG fixed 2026-12-10: total_chunks was computed once from the
    # initial chunk size, so after the scanner shrank the chunk on a
    # range-limit error the progress line printed counts past the
    # stated total — verified with a mocked range-limit error
    # (chunk 1000 -> 100 over 3000 blocks): the log printed
    # "25/3 chunks" and "30/3 chunks". The total is now recomputed
    # at log time from the chunks already done plus the chunks still
    # needed at the current chunk size, so it stays truthful.
    done = 0
    while cursor <= end_block:
        chunk_end = min(cursor + chunk - 1, end_block)
        try:
            logs = logs_client.get_logs(cursor, chunk_end, topics)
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
        if not isinstance(logs, list):
            # A node can answer eth_getLogs with a null result
            # (syncing node — the same failure block_number() guards
            # against). This used to fall through `logs or []`, so
            # the chunk silently counted as "no approvals" and a
            # wallet could be reported clean on the word of a node
            # that never answered (verified with a mocked null
            # result: the scan returned zero pairs, no error). A
            # missing/non-list result is an RpcError instead, so
            # main() reports the failed scan rather than a false
            # all-clear.
            raise RpcError(
                f"eth_getLogs returned no result for blocks "
                f"{cursor}-{chunk_end} (null/non-list response)")
        for entry in logs:
            entry_topics = entry.get("topics", [])
            if len(entry_topics) < 3:
                continue
            token = entry.get("address", "").lower()
            second = "0x" + entry_topics[2][26:].lower()
            block = int(entry.get("blockNumber", "0x0"), 16)
            if entry_topics[0].lower() == APPROVAL_FOR_ALL_TOPIC0.lower():
                approved = decode_uint256(entry.get("data", "0x")) not in (
                    None, 0)
                key = (token, second)
                if key not in operators or block > operators[key][0]:
                    operators[key] = (block, approved)
            else:
                # Approval. ERC-20 and ERC-721 share the topic, but not
                # the layout: ERC-20 indexes (owner, spender) and puts
                # the amount in data, while ERC-721 indexes
                # (owner, approved, tokenId) and leaves data empty. A
                # 4-topic log is therefore an ERC-721 approval and its
                # tokenId is topics[3]; a 3-topic log is ERC-20-style.
                key = (token, second)
                if key not in pairs or block > pairs[key]:
                    pairs[key] = block
                if len(entry_topics) >= 4:
                    try:
                        token_id = int(entry_topics[3], 16)
                    except ValueError:
                        token_id = None
                    if token_id is not None:
                        token_ids.setdefault(key, {})[token_id] = block
                else:
                    erc20_pairs.add(key)
        done += 1
        if done % 25 == 0 or chunk_end == end_block:
            remaining = (0 if chunk_end >= end_block else
                         (end_block - chunk_end + chunk - 1) // chunk)
            log(f"  [scan] {done}/{done + remaining} chunks, "
                f"{len(pairs)} approval pairs and "
                f"{len(operators)} operator approvals found so far")
        cursor = chunk_end + 1
    return pairs, token_ids, operators, erc20_pairs


def fetch_token_meta(rpc, token, curated_symbol):
    """symbol() + decimals() for a token contract; tolerant of failures."""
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
    return symbol or "UNKNOWN", decimals


def fetch_pair(rpc, token, spender, owner, known_name, curated_symbol):
    """Current allowance + token metadata for one (token, spender) pair."""
    try:
        data = rpc.eth_call(
            token, ALLOWANCE_SELECTOR
            + encode_address_arg(owner) + encode_address_arg(spender))
        allowance = decode_uint256(data)
    except RpcError:
        allowance = None
    symbol, decimals = fetch_token_meta(rpc, token, curated_symbol)
    return {
        "kind": "erc20",
        "token": token,
        "spender": spender,
        "spender_name": known_name,
        "symbol": symbol,
        "decimals": decimals,
        "allowance": allowance,
        "token_id": None,
    }


def fetch_nft_approval(rpc, token, token_id, curated_symbol):
    """Current state of one ERC-721 single-token approval.

    allowance() does not exist on ERC-721, so the live state comes from
    getApproved(tokenId). Returns a row dict, or None when the contract
    does not answer like an ERC-721 (caller counts it unreadable).
    The spender shown is whoever getApproved() reports *now* — the
    approval may have been reassigned since the scanned event.
    """
    try:
        data = rpc.eth_call(
            token, GET_APPROVED_SELECTOR + f"{token_id:064x}")
    except RpcError:
        return None
    approved = decode_address_word(data)
    if approved is None:
        return None
    symbol, decimals = fetch_token_meta(rpc, token, curated_symbol)
    return {
        "kind": "erc721",
        "token": token,
        "spender": approved,
        # spender_name resolved by the caller: the approval may have
        # been reassigned to a different address since the event.
        "spender_name": None,
        "symbol": symbol,
        "decimals": decimals,
        "allowance": None,
        "token_id": token_id,
        "approved_live": approved != "0x" + "00" * 20,
    }


def fetch_operator_approval(rpc, token, operator, owner, known_name,
                            curated_symbol):
    """Current state of one ERC-721 ApprovalForAll (operator) approval."""
    try:
        data = rpc.eth_call(
            token, IS_APPROVED_FOR_ALL_SELECTOR
            + encode_address_arg(owner) + encode_address_arg(operator))
    except RpcError:
        return None
    value = decode_uint256(data)
    if value is None:
        return None
    symbol, decimals = fetch_token_meta(rpc, token, curated_symbol)
    return {
        "kind": "erc721_operator",
        "token": token,
        "spender": operator,
        "spender_name": known_name,
        "symbol": symbol,
        "decimals": decimals,
        "allowance": None,
        "token_id": None,
        "approved_live": value != 0,
    }


def curated_check(rpc, owner, cfg, pairs, workers):
    """Allowance-check curated tokens x known spenders into `pairs`.

    Returns (found, failed): pairs with a non-zero allowance are
    added to `pairs` (block unknown), and `failed` counts pairs
    whose allowance() call could not be read at all.

    BUG fixed 2026-12-19: a failed allowance() call used to be
    swallowed as value=None and counted exactly like a zero
    allowance, so if the RPC died during the curated check the
    tool printed "Curated check added 0 older approvals" and
    could report a wallet clean on the word of a node that
    never answered (verified with a mocked RPC raising RpcError
    for every call: 0 found, no warning). Failures are now
    counted and surfaced by the caller, like the unreadable
    rows from the event scan.
    """
    jobs = []
    for _name, token in cfg["tokens"]:
        for _spender_name, spender in cfg["spenders"].items():
            key = (token.lower(), spender.lower())
            if key not in pairs:
                jobs.append(key)
    found = 0
    failed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        def _allow(job):
            token, spender = job
            try:
                data = rpc.eth_call(
                    token, ALLOWANCE_SELECTOR
                    + encode_address_arg(owner)
                    + encode_address_arg(spender))
            except RpcError:
                return job, None, True
            value = decode_uint256(data)
            # Any answer that is not a uint256 is as unreadable as
            # a failed call, not a zero allowance. BUG fixed
            # 2026-12-23: a null result (syncing node) or "0x"
            # (no return data) was exempted here, so it counted
            # exactly like a real zero allowance (verified with a
            # mocked RPC returning None / "0x": 0 found, 0 failed)
            # — the same false all-clear the 2026-12-19 fix closed
            # for raised errors. A real zero allowance returns a
            # full 32-byte word and decodes to 0, not None.
            return job, value, value is None
        for (token, spender), value, unreadable in pool.map(_allow, jobs):
            if unreadable:
                failed += 1
            elif value:
                pairs[(token, spender)] = None  # block unknown
                found += 1
    return found, failed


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
                             "/ ApprovalForAll events (default: 10000)")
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
    if args.workers <= 0:
        parser.error("--workers must be positive")
    if args.chunk is not None and args.chunk <= 0:
        parser.error("--chunk must be positive")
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
    print(f"Latest block: {latest} — scanning Approval and "
          f"ApprovalForAll events from block {start_block} "
          f"(~{approx_days:.1f} days back)")
    try:
        pairs, token_ids, operators, erc20_pairs = scan_approval_logs(
            logs_client, owner, start_block, latest, chunk)
    except RpcError as exc:
        print(f"ERROR: log scan failed: {exc}", file=sys.stderr)
        return 1
    print(f"Found {len(pairs)} distinct (token, spender) pairs and "
          f"{len(operators)} operator approvals in the scanned window.")

    curated_symbols = {addr.lower(): name for name, addr in cfg["tokens"]}
    known_spenders = {addr.lower(): name
                      for name, addr in cfg["spenders"].items()}

    # Method 2: current allowances of curated tokens to known spenders.
    # Catches older approvals that predate the scanned window.
    curated_failed = 0
    if not args.skip_curated:
        print("Checking curated tokens against known spenders "
              f"({len(cfg['tokens'])} tokens x "
              f"{len(cfg['spenders'])} spenders)...")
        found, curated_failed = curated_check(
            rpc, owner, cfg, pairs, args.workers)
        print(f"Curated check added {found} older approvals.")
        if curated_failed:
            print(f"WARNING: {curated_failed} curated allowance "
                  "checks could not be read (RPC failure or "
                  "non-uint256 answer) — older approvals to known "
                  "spenders may be missing from this report. "
                  "Retry, or pass --rpc for a healthier node.")

    if not pairs and not operators:
        print("\nNo non-zero approvals found. Either the wallet never "
              "approved any token, or every approval is older than the "
              "scanned window and outside the curated token list.")
        if curated_failed:
            print(f"NOTE: {curated_failed} curated checks were "
                  "unreadable, so this is NOT a confirmed all-clear "
                  "for older approvals to known spenders.")
        print("Increase --blocks, or pass --rpc for a node with a larger "
              "eth_getLogs range.")
        if args.json:
            # Previously --json silently wrote nothing on this path, so
            # a caller waiting on the file saw a missing output with a
            # zero exit code. Always write the (empty) result.
            payload = build_json_payload(
                owner, args.chain, cfg["chain_id"], start_block, latest,
                [], 0, 0, curated_failed)
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            print(f"\nFull results written to {args.json}")
        return 0

    print(f"Fetching current allowances for {len(pairs)} pairs and "
          f"{len(operators)} operator approvals...")
    rows = []
    n_unreadable = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        # ERC-20 path: allowance() decides the token type. A pair whose
        # allowance() call returns nothing is not an ERC-20 (or a broken
        # one) — its Approval events are re-probed as ERC-721 below.
        futures = [
            pool.submit(fetch_pair, rpc, token, spender, owner,
                        known_spenders.get(spender),
                        curated_symbols.get(token))
            for (token, spender) in sorted(pairs)
        ]
        # One getApproved() probe per (token, tokenId): the same token
        # can appear under several historical (token, spender) pairs
        # (approved to A, later re-approved to B), and probing it once
        # also keeps the report free of duplicate rows.
        nft_jobs = {}
        for fut in futures:
            row = fut.result()
            key = (row["token"], row["spender"])
            row["last_seen_block"] = pairs[key]
            ids = token_ids.get(key, {})
            if row["allowance"] is not None:
                # A pair with 4-topic logs only is an ERC-721
                # approval: an allowance() answer for it is a
                # fallback's 0 or garbage, not an ERC-20 allowance,
                # so it must not be reported as an ERC-20 row (it
                # would show up as a phantom revoked — or live —
                # approval for a contract that holds none). A pair
                # that also saw a 3-topic event is a hybrid
                # (ERC-404) and keeps its real ERC-20 row.
                if not ids or key in erc20_pairs:
                    rows.append(row)
            if not ids:
                if row["allowance"] is None:
                    # allowance() answered nothing and no ERC-721
                    # tokenId was seen: not a token this tool can read.
                    n_unreadable += 1
                continue
            # A 4-topic Approval log proves this pair is (also) an
            # ERC-721 approval, whatever allowance() returned: a
            # fallback/proxy can answer allowance() with 0 or garbage
            # for an NFT contract, and hybrid ERC-404 tokens answer
            # both. Probe getApproved() for every tokenId seen instead
            # of trusting the allowance() result alone.
            for token_id in sorted(ids):
                job_key = (row["token"], token_id)
                job_block = token_ids[key][token_id]
                if (job_key not in nft_jobs
                        or job_block > nft_jobs[job_key][0]):
                    nft_jobs[job_key] = (
                        job_block, curated_symbols.get(row["token"]))
        nft_items = sorted(nft_jobs.items())
        nft_futures = [
            pool.submit(fetch_nft_approval, rpc, token, token_id, symbol)
            for ((token, token_id), (_block, symbol)) in nft_items
        ]
        for ((token, token_id), (block, _symbol)), fut in zip(
                nft_items, nft_futures):
            nft = fut.result()
            if nft is None:
                n_unreadable += 1
                continue
            nft["spender_name"] = known_spenders.get(nft["spender"])
            nft["last_seen_block"] = block
            rows.append(nft)
        # Operator approvals: isApprovedForAll() is the live state.
        op_futures = [
            pool.submit(fetch_operator_approval, rpc, token, operator,
                        owner, known_spenders.get(operator),
                        curated_symbols.get(token))
            for (token, operator) in sorted(operators)
        ]
        for fut in op_futures:
            row = fut.result()
            if row is None:
                n_unreadable += 1
                continue
            row["last_seen_block"] = operators[
                (row["token"], row["spender"])][0]
            rows.append(row)

    live = [r for r in rows
            if (r["kind"] == "erc20" and r["allowance"])
            or (r["kind"] in ("erc721", "erc721_operator")
                and r["approved_live"])]
    revoked = [r for r in rows
               if (r["kind"] == "erc20" and r["allowance"] == 0)
               or (r["kind"] in ("erc721", "erc721_operator")
                   and not r["approved_live"])]
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    for row in live:
        if row["kind"] == "erc20":
            row["risk"], row["reason"] = risk_for(
                row["allowance"], row["spender_name"] is not None)
        else:
            row["risk"], row["reason"] = risk_for_nft(
                row["kind"], row["spender_name"] is not None)
    live.sort(key=lambda r: (order[r["risk"]], r["symbol"]))

    print()
    print(f"{'TOKEN':10} {'ALLOWANCE':>22}  {'RISK':6}  SPENDER")
    print("-" * 100)
    for row in live:
        spender = row["spender_name"] or row["spender"]
        amount = amount_for_row(row)
        print(f"{row['symbol'][:10]:10} {amount:>22}  {row['risk']:6}  "
              f"{spender}")
        print(f"{'':10} {'':>22}  {'':6}  {row['spender']}")
    print("-" * 100)
    n_high = sum(1 for r in live if r["risk"] == "HIGH")
    n_med = sum(1 for r in live if r["risk"] == "MEDIUM")
    n_low = sum(1 for r in live if r["risk"] == "LOW")
    print(f"\nLive approvals: {len(live)} "
          f"({n_high} HIGH, {n_med} MEDIUM, {n_low} LOW) | "
          f"revoked/zero: {len(revoked)} | unreadable: {n_unreadable}")
    n_erc20 = sum(1 for r in live if r["kind"] == "erc20")
    n_nft = sum(1 for r in live if r["kind"] == "erc721")
    n_ops = sum(1 for r in live if r["kind"] == "erc721_operator")
    if n_nft or n_ops:
        print(f"  of which: {n_erc20} ERC-20, {n_nft} NFT single-token, "
              f"{n_ops} NFT operator")
    print("UNLIMITED includes max approvals partially spent (allowance "
          "within dust of 2^256-1).")
    if n_unreadable:
        print("Unreadable rows are non-standard tokens, or approvals "
              "whose contract did not answer allowance() / "
              "getApproved() — check them manually on the explorer.")
    if n_high:
        print("\n!! HIGH RISK: unlimited allowance to an unknown spender, "
              "or an NFT operator approval to an unknown contract. That "
              "contract can move the token / NFTs from this wallet. "
              "Revoke it unless you fully trust the contract.")
    print("\nHow to revoke (costs gas, never share keys or sign blindly):")
    print(f"  - revoke.cash — paste the wallet address, connect, revoke.")
    print(f"  - {cfg['explorer']}/tokenapprovalchecker"
          f"?search={owner}")
    print("  - Or revoke from your wallet's own approvals / connected-"
          "sites screen.")

    if args.json:
        payload = build_json_payload(
            owner, args.chain, cfg["chain_id"], start_block, latest,
            live, len(revoked), n_unreadable, curated_failed)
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
