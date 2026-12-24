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

# Arbitrum / Polygon / Base / Optimism / Avalanche, save full results as JSON
python checker.py --address <addr> --chain avalanche --json out.json

# Use your own node (no key needed for public ones either)
python checker.py --address <addr> --rpc https://my-node.example
```

Options:

| Flag | Description |
| --- | --- |
| `--address` | Wallet address to inspect (required) |
| `--chain` | `ethereum` (default), `bsc`, `arbitrum`, `polygon`, `base`, `optimism`, `avalanche` |
| `--blocks` | Recent blocks to scan for Approval events (default `10000`) |
| `--chunk` | `eth_getLogs` block range per request (default: chain default; shrinks automatically on range errors) |
| `--rpc` | Custom RPC endpoint, tried first for all calls |
| `--logs-rpc` | Custom RPC endpoint for the log scan |
| `--skip-curated` | Skip the curated token/spender allowance check |
| `--workers` | Parallel RPC workers (default `8`) |
| `--json FILE` | Also write full results as JSON |

## How it works

1. **Event scan** — fetches `Approval` and `ApprovalForAll` events
   where the wallet is the owner, over the recent block window, via
   `eth_getLogs` with a topic filter. Free public nodes cap the range
   per request (often 100 blocks), so the scanner chunks the window
   and shrinks the chunk automatically when a node complains.
   `Approval` covers ERC-20 allowances and ERC-721 single-token
   approvals (the two share one event signature, but ERC-721 indexes
   the tokenId as a third topic while ERC-20 puts the amount in the
   log data — the scanner tells them apart). `ApprovalForAll` covers
   ERC-721 operator approvals.
2. **Curated check** — calls `allowance()` for widely used tokens
   against well-known protocol contracts (Uniswap, 1inch, OpenSea,
   Aave, PancakeSwap, …). This catches older approvals that predate
   the scanned window. It covers ERC-20 only; older NFT approvals
   are not in the curated list.
3. **Current state** — for every (token, spender) pair found, it reads
   the *current* allowance with `eth_call`, plus the token's symbol
   and decimals, and flags the risk. Pairs whose `allowance()` call
   returns nothing are probed as ERC-721 instead: `getApproved()`
   for each tokenId seen (single-token approvals) and
   `isApprovedForAll()` for operator approvals. An approval that was
   revoked or reassigned since the scanned event is reported by its
   current state, not by the stale event. A pair with 4-topic
   `Approval` logs is probed as ERC-721 (`getApproved()`) whatever
   `allowance()` returned — a fallback/proxy can answer `allowance()`
   with 0 or garbage for an NFT contract, and hybrid ERC-404 tokens
   answer both — so the NFT approval is never hidden behind a
   misleading `allowance()` result. Conversely, a pair whose logs are
   all 4-topic is never reported as an ERC-20 row even if
   `allowance()` answers: that answer is a fallback's 0/garbage, not
   an allowance, and reporting it would invent a phantom approval.
   A hybrid (ERC-404) pair shows both 3-topic and 4-topic events and
   keeps both rows.

## Risk model

| Risk | Meaning |
| --- | --- |
| HIGH | Unlimited (`2^256 - 1`) ERC-20 allowance to an **unknown** spender, or an NFT **operator** approval to an unknown contract — that contract can move all of that token / every NFT in that collection from the wallet |
| MEDIUM | Unlimited allowance to a known protocol, any allowance to an unknown spender, an NFT operator approval to a known protocol, or a single-NFT approval to an unknown spender |
| LOW | Limited allowance to a known protocol, or a single-NFT approval to a known protocol |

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
- ERC-721 (NFT) approvals are covered: single-token `Approval` events
  are decoded with their tokenId (shown as `NFT #<id>`, live state via
  `getApproved()`), and `ApprovalForAll` operator approvals are scanned
  and shown as `ALL NFTs` (live state via `isApprovedForAll()`). An
  operator approval is graded like an unlimited allowance — it can move
  every NFT of that collection. The curated check is ERC-20 only, so an
  NFT approval older than the scanned window is missed unless the
  collection was approved again recently.
- Non-standard tokens (e.g. a `symbol()` that returns `bytes32`) are
  shown with the curated label or as `UNKNOWN`.
- Public RPCs are rate-limited; if a run fails, retry — the client
  rotates endpoints with backoff. For large windows, use your own node.

## Security

- No private keys, seed phrases, or signatures — ever. If any tool
  claiming to "check approvals" asks for them, it is a scam.
- The tool makes only read-only JSON-RPC calls (`eth_blockNumber`,
  `eth_getLogs`, `eth_call`) to public endpoints.
- Contract addresses in `chains.py` (tokens, known spenders, RPC
  endpoints) were verified on-chain on 2026-12-02 (Base: 2026-12-03 —
  USDC, WETH, DAI, cbETH by `symbol()`; all spenders by deployed code;
  a presumed WBTC address did not verify and is not listed).
  AERO and USDbC on Base failed `symbol()` on 2026-12-03 but verified
  on retry 2026-12-04 (code + `symbol()`) and were added then.
  Optimism (chain 10) was added 2026-12-04: USDC, USDT, WETH, DAI,
  OP, WBTC, LINK by `symbol()` + deployed code, all 7 spenders by
  deployed code; a presumed Velodrome Router address had no code
  and is not listed.
  Avalanche C-Chain (43114) was added 2026-12-05: USDC, USDt,
  WETH.e, WAVAX, DAI.e, WBTC.e, LINK.e, JOE, GMX by `symbol()` +
  deployed code; 7 spenders by deployed code (Permit2, Seaport,
  Seaport Conduit, 1inch v5, Trader Joe LBRouter v2.1, Aave V3 Pool,
  Pangolin Router). The Uniswap V3 SwapRouter / SwapRouter02
  addresses hold no code on Avalanche and are not listed for that
  chain. First-guess USDC/JOE/LINK addresses from memory were wrong
  and were corrected against CoinGecko listings before verification.
  BRETT (Base) and CoW Protocol GPv2Settlement (Ethereum, Arbitrum,
  Base, Optimism, Polygon) added 2026-12-06 — see the header note.
  Uniswap Universal Router (Ethereum, BSC, Arbitrum, Polygon, Base,
  Optimism — 17,958 bytes deployed code, identical on all six) and
  cbBTC on Base (symbol() "cbBTC", decimals() 8) added 2026-12-07;
  a from-memory cbBTC address 2 hex chars short was caught by the
  RPC and not used.
  1inch Aggregation Router v6 (Ethereum, BSC, Arbitrum, Polygon,
  Base, Optimism, Avalanche — deployed code verified on all seven:
  24,294 bytes on Ethereum/BSC/Arbitrum/Polygon, 24,151 on
  Base/Optimism, 24,545 on Avalanche), USDe on Ethereum (symbol()
  "USDe", decimals() 18) and wstETH on Arbitrum (symbol() "wstETH",
  decimals() 18) added 2026-12-08; a from-memory wstETH address for
  Optimism was 1 hex char short (odd-length hex, RPC rejected it)
  and is not listed.
  wstETH on Optimism (0x1F32b1c2345538c0c6f582fCB022739c4A194Ebb —
  Lido docs, Optimism part; code 3,296 bytes, symbol() "wstETH",
  decimals() 18) and wstETH on Base
  (0xc1CBa3fCea344f92D9239c08C0568f6F2F0ee452 — Lido docs, Base part;
  code 3,296 bytes, symbol() "wstETH", decimals() 18) plus Pendle
  Router V4 as a spender on Ethereum, BSC, Arbitrum, Base and
  Optimism (Pendle docs; deployed code verified on all five — 287
  bytes, the EIP-2535 diamond proxy, identical) added 2026-12-09.
  0x Exchange Proxy as a spender on Ethereum, BSC, Arbitrum,
  Polygon and Base (0x docs; deployed code verified on all five —
  1,229 bytes on Ethereum, 1,195 bytes on the other four; NOT on
  Optimism — no code at that address there) plus wstETH
  (0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0 — code 6,492 bytes,
  symbol() "wstETH", decimals() 18) and USDS
  (0xdC035D45d973E3EC169d2276DDab16f1e407384F — code 170 bytes, the
  UUPS proxy, symbol() "USDS", decimals() 18) on Ethereum, also
  added 2026-12-09; two more from-memory addresses were caught by
  verification and not used (a 0x Proxy address ending ...ba537 and
  a USDS address ending ...7EBB8, both with no code deployed).
  Fix 2026-12-09: RpcClient.block_number() crashed with an uncaught
  TypeError when a node answered eth_blockNumber with a null result
  (syncing node) — main() only catches RpcError there, so the user
  got a raw traceback instead of the clean "could not reach any RPC
  endpoint" error; a missing or unparseable result is now an
  RpcError.
  Fix 2026-12-09: decode_symbol() capped ABI-encoded symbols at 64
  chars, so a token with a longer symbol decoded as UNKNOWN; the cap
  is now 256 and the ABI offset word is validated.
  Uniswap V4 PoolManager added 2026-12-10 as a spender on all seven
  chains (addresses from the docs.eco.com V4 deployments page; V4
  addresses differ per chain — 24,009 bytes of deployed code
  verified on every chain, identical).
  Fix 2026-12-10: the log-scan progress line computed its total
  once from the initial chunk size, so after the scanner shrank the
  chunk on a range-limit error it printed counts past the stated
  total (mocked range-limit error, chunk 1000 -> 100 over 3000
  blocks: the log printed "25/3 chunks" and "30/3 chunks"); the
  total is now recomputed at log time from chunks done plus chunks
  still needed at the current chunk size ("25/30", "30/30").
  Balancer V2 Vault added 2026-12-11 as a spender on all seven
  chains (same address on every chain — docs.eco.com, Coinbase
  Balancer plugin docs, balancer-subgraph-v2; deployed code
  verified on all seven, 24,512 bytes each; a from-memory address
  1 hex char short was caught by the RPC and not used).
  Fix 2026-12-11: four curated token labels no longer matched
  on-chain symbol() (Polygon USDT is now "USDT0" and WMATIC is now
  "WPOL" after the USDT0 / MATIC→POL migrations; BSC CAKE's symbol
  is "Cake" and Arbitrum GMX's is "GMx"); the labels now match
  symbol() again.
  LI.FI Diamond added 2026-12-12 as a spender on all seven chains
  (same address on every chain — docs.li.fi states the classic
  approve() flow approves tokens to the Diamond; deployed code
  verified on all seven, 5,176 bytes each, bytecode identical
  except on Base where the hash differs at the same size).
  CoW Protocol GPv2VaultRelayer
  (0xC92E8bdf79f0507f65a392b0ab4667716BFE0110) added 2026-12-13 as
  a spender on all seven chains (same address on every chain;
  deployed code verified on all seven, 4,590 bytes each, bytecode
  identical). The VaultRelayer is the contract CoW traders
  actually approve() — GPv2Settlement pulls the sell token through
  it — so the standing allowance from a CoW Swap sits there and
  the curated check previously missed it. From-memory candidate
  addresses for KyberSwap MetaAggregationRouterV2, Odos Router V2,
  a SushiSwap RouteProcessor and an Across SpokePool were probed
  the same day, held no code on any chain, and were not used.
  Curated coverage after this addition (tokens / spenders):
  Ethereum 17/17, BSC 7/14, Arbitrum 11/16, Polygon 10/16,
  Base 9/16, Optimism 8/15, Avalanche 9/12.
  KyberSwap MetaAggregationRouterV2
  (0x6131B5fae19EA4f9D964eAc0408E4408b66337b5 — same address on
  all seven chains per Kyber's docs; deployed code verified on
  all seven, 18,652 bytes except 18,312 on Base; the variant
  probed and rejected 2026-12-13 was a wrong from-memory address),
  Velora (ParaSwap) Augustus V6.2
  (0x6A000F20005980200259B80c5102003040001068 — same address on
  all seven chains, the router itself is the approval spender for
  market swaps; deployed code verified on all seven, 24,562 bytes
  except 23,957 on Avalanche) and Morpho Blue (singleton lending
  contract; addresses from Morpho's docs and different per chain
  except Ethereum/Base, which share
  0xBBBBBbbBBb9cC5e90e3b3Af64bdAF62C37EEFFCb; deployed code
  verified on all seven, 15,623 bytes on Ethereum/Base and 15,582
  on BSC/Arbitrum/Polygon/Optimism/Avalanche, `owner()` answering
  on each) added 2026-12-14 as spenders on all seven chains. The
  Ethereum/Base Morpho address was probed on the other chains and
  not used there: no code on Arbitrum/Polygon/Optimism/Avalanche,
  and on BSC it holds code whose `owner()` is not the Morpho DAO
  Safe — a lookalike at the famous address, not the official BSC
  deployment, so it is not listed for BSC.
  Curated coverage after this addition (tokens / spenders):
  Ethereum 17/20, BSC 7/17, Arbitrum 11/19, Polygon 10/19,
  Base 9/19, Optimism 8/18, Avalanche 9/15.
  Curve Router NG added 2026-12-15 as a spender on all seven
  chains (addresses from Curve's official deployments.json;
  deployed code verified on all seven with `version()` answering
  on each — 1.2.0 on Ethereum, 15,254 bytes; 1.1.0 on the other
  six, 12,586 bytes on BSC/Arbitrum/Base, 13,572 on
  Polygon/Avalanche, 13,338 on Optimism; Polygon, Optimism and
  Avalanche share one address), plus the older Ethereum Router
  NG v1.1 (`version()` "1.1.0", 15,552 bytes) where older Curve
  approvals still sit. Across SpokePool added the same day on
  Ethereum, Arbitrum, Polygon, Base and Optimism (per-chain UUPS
  proxy users approve when bridging through Across; deployed
  code verified on all five, 680 bytes and bytecode identical,
  `owner()` on Ethereum is the Across HubPool; NOT on
  BSC/Avalanche — the Ethereum address holds no code there).
  Aerodrome Router on Base (23,581 bytes) and Velodrome V2
  Router on Optimism (24,479 bytes) also added 2026-12-15 —
  each chain's main ve(3,3) DEX router; each holds no code on
  the other's chain, so each is listed only on its own.
  Curated coverage after this addition (tokens / spenders):
  Ethereum 17/23, BSC 7/18, Arbitrum 11/21, Polygon 10/21,
  Base 9/22, Optimism 8/21, Avalanche 9/16.
  Fix 2026-12-15: a node answering with an explicit
  `"error": null` alongside its result made every call to it
  fail (`None.get(...)` in the response parser — verified with
  a mocked `{"result": "0x123", "error": null}` response);
  only a truthy error is now treated as an error, and a
  non-dict error value or non-dict response is reported
  cleanly instead of crashing the parser.
  SushiSwap Route Processor 5
  (0xf2614A233c7C3e7f08b1F887Ba133a13f1eb2c55 — same address
  on all seven chains, the router SushiSwap swaps approve;
  deployed code verified on all seven, 15,779 bytes and
  bytecode identical, `owner()` the same on every chain) and
  Socket Gateway (0x3a23F943181408EAC424116Af7b7790c94Cb97a5
  — same address on all seven chains, the Bungee/Socket
  bridge-aggregator entry contract users approve when
  bridging, whose standing approvals the Jan 2024 route
  exploit drained; deployed code verified on all seven,
  24,305 bytes each, `owner()` the same on every chain)
  added 2026-12-19 as spenders on all seven chains. An Odos
  Router V2 candidate labelled on Arbitrum held no code on
  the other six chains and was not listed.
  Curated coverage after this addition (tokens / spenders):
  Ethereum 17/25, BSC 7/20, Arbitrum 11/23, Polygon 10/23,
  Base 9/24, Optimism 8/23, Avalanche 9/18.
  Fix 2026-12-19: a failed curated `allowance()` call was
  swallowed as a zero allowance, so an RPC dying during the
  curated check printed "added 0 older approvals" and could
  report a wallet clean on the word of a node that never
  answered; unreadable curated checks are now counted,
  warned about (including on the no-approvals path, which no
  longer reads as a confirmed all-clear), and reported as
  `curated_unreadable` in JSON. The same fix rejects
  `allowance()` answers longer than 32 bytes as unreadable
  instead of parsing them into a value above `2^256-1` that
  reported as UNLIMITED.
  OpenOcean Exchange
  (0x6352a56caadC4F1E25CD6c75970Fa768A3304e64 — same address
  on all seven chains, the exchange proxy OpenOcean's API
  docs return as the swap target users approve; deployed code
  verified on all seven, 2,092 bytes and bytecode identical
  except Base at 2,161 bytes, `owner()` answering on each)
  added 2026-12-23 as a spender on all seven chains. Odos
  Router V2's Arbitrum-labelled address was re-probed the
  same day and still holds code only on Arbitrum (14,721
  bytes), so Odos remains unlisted pending per-chain registry
  verification.
  Curated coverage after this addition (tokens / spenders):
  Ethereum 17/26, BSC 7/21, Arbitrum 11/24, Polygon 10/24,
  Base 9/25, Optimism 8/24, Avalanche 9/19.
  Fix 2026-12-23: a curated `allowance()` call answered with
  a null result (syncing node) or `"0x"` (no return data) was
  counted exactly like a real zero allowance, so a node that
  never really answered could still produce a clean curated
  report; any answer that is not a uint256 now counts as
  unreadable (a real zero returns a full 32-byte word).
  Regression tests in `test_checker.py` (mocked RPC, no
  network).
  Fix 2026-12-14: an `eth_getLogs` chunk answered with a null
  result (syncing node) was silently treated as "no approvals in
  this chunk", so a wallet could be reported clean on the word
  of a node that never answered; a null/non-list result is now an
  error and the scan reports its failure instead of a false
  all-clear.
  Fix 2026-12-13: decode_symbol()'s bytes32 path skipped the
  printable-ASCII check its ABI-string path applies, so a token
  whose symbol() returned a bytes32 containing ESC/newline/DEL
  bytes had them printed verbatim into the report (ANSI escapes
  could overwrite terminal lines, a newline could forge an extra
  approval row); both paths now apply the same check and such a
  symbol falls back to the curated label / UNKNOWN.
  Fix 2026-12-12: an --address with a trailing newline passed
  validation (the regex used $, which also matches just before a
  final newline) and then produced a malformed 67-char topic /
  calldata downstream instead of the clean validation error; the
  pattern now ends with \Z.
  Fix 2026-12-08: a pair whose Approval logs are all 4-topic
  (ERC-721) is no longer reported as an ERC-20 row when allowance()
  answers — that answer is a fallback's 0/garbage, not an allowance;
  hybrids (ERC-404) with both 3-topic and 4-topic events keep both
  rows.
