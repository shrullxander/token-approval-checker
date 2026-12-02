# Token Approval Checker

List the ERC-20 token approvals (allowances) of any EVM wallet, with risk
flags — so you can spot unlimited approvals to unknown contracts and
revoke them before they are abused.

**Read-only.** It only queries public RPC data. It never asks for a
private key, seed phrase, wallet connection, or signature, and it never
performs a revoke itself.

## Install

```bash
pip install -r requirements.txt
```

Python 3.10+. The only dependency is `requests`.

## Usage

```bash
# Ethereum (default), last 10,000 blocks (~1.4 days)
python checker.py --address 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045

# BSC, larger window
python checker.py --address <addr> --chain bsc --blocks 50000

# Arbitrum / Polygon, save full results as JSON
python checker.py --address <addr> --chain arbitrum --json out.json

# Use your own node (no key needed for public ones either)
python checker.py --address <addr> --rpc https://my-node.example
```

Options:

| Flag | Description |
| --- | --- |
| `--address` | Wallet address to inspect (required) |
| `--chain` | `ethereum` (default), `bsc`, `arbitrum`, `polygon` |
| `--blocks` | Recent blocks to scan for Approval events (default `10000`) |
| `--chunk` | `eth_getLogs` block range per request (default: chain default; shrinks automatically on range errors) |
| `--rpc` | Custom RPC endpoint, tried first for all calls |
| `--logs-rpc` | Custom RPC endpoint for the log scan |
| `--skip-curated` | Skip the curated token/spender allowance check |
| `--workers` | Parallel RPC workers (default `8`) |
| `--json FILE` | Also write full results as JSON |

## How it works

1. **Event scan** — fetches `Approval` events where the wallet is the
   owner, over the recent block window, via `eth_getLogs` with a topic
   filter. Free public nodes cap the range per request (often 100
   blocks), so the scanner chunks the window and shrinks the chunk
   automatically when a node complains.
2. **Curated check** — calls `allowance()` for widely used tokens
   against well-known protocol contracts (Uniswap, 1inch, OpenSea,
   Aave, PancakeSwap, …). This catches older approvals that predate
   the scanned window.
3. **Current state** — for every (token, spender) pair found, it reads
   the *current* allowance with `eth_call`, plus the token's symbol
   and decimals, and flags the risk.

## Risk model

| Risk | Meaning |
| --- | --- |
| HIGH | Unlimited (`2^256 - 1`) allowance to an **unknown** spender — that contract can move all of that token from the wallet |
| MEDIUM | Unlimited allowance to a known protocol, or any allowance to an unknown spender |
| LOW | Limited allowance to a known protocol |

## How to revoke

Revoking costs gas and must be done by the wallet owner. This tool only
reports; it never revokes.

- [revoke.cash](https://revoke.cash/) — paste the wallet address and revoke from there.
- The chain explorer's approval checker, e.g. Etherscan's Token Approval Checker.
- Your wallet's own approvals / connected-sites screen.

## Coverage limits (read this)

- The event scan only sees approvals **inside the scanned block window**
  (`--blocks`, default 10,000). Older approvals are only found if they
  involve a curated token and a known spender. Increase `--blocks` or
  point `--rpc` at your own node (Alchemy/Infura/…) for deeper history.
- ERC-721 (NFT) `Approval` events share the same event signature, so
  an NFT approval may appear as an "unreadable" row. This tool covers
  ERC-20 allowances; NFT `ApprovalForAll` is not scanned.
- Non-standard tokens (e.g. a `symbol()` that returns `bytes32`) are
  shown with the curated label or as `UNKNOWN`.
- Public RPCs are rate-limited; if a run fails, retry — the client
  rotates endpoints with backoff. For large windows, use your own node.

## Security

- No private keys, seed phrases, or signatures — ever. If any tool
  claiming to "check approvals" asks for them, it is a scam.
- The tool makes only read-only JSON-RPC calls (`eth_blockNumber`,
  `eth_getLogs`, `eth_call`, `eth_getCode`) to public endpoints.
- Contract addresses in `chains.py` (tokens, known spenders, RPC
  endpoints) were verified on-chain on 2026-12-02.
