"""Chain configuration for token-approval-checker.

Public, no-key RPC endpoints verified 2026-12-02. Free public nodes are
rate-limited and restrict eth_getLogs ranges, so each chain lists:
  - "rpcs": endpoints used for eth_call / eth_blockNumber.
  - "logs_rpcs": endpoints that accept address-less eth_getLogs queries
    (topic-filtered Approval scans). "logs_chunk" is a safe starting
    block range; the scanner adapts it down automatically on range errors.
  - "tokens": widely used ERC-20 contracts, checked for older approvals
    to known spenders that may fall outside the scanned block window.
    Every address below was verified on-chain (symbol() call) 2026-12-02,
    except Base (2026-12-03) and Optimism (2026-12-04) and Avalanche
    (2026-12-05). Candidates that did NOT verify and were left out: on
    Base, AERO and USDbC (symbol() call rejected by the node on
    2026-12-03 — both verified on retry 2026-12-04 and added) and the
    presumed WBTC address (no code deployed there); on Optimism, a
    presumed Velodrome Router address (no code deployed there); on
    Avalanche, the first-guess USDC/JOE/LINK addresses (wrong addresses
    from memory — corrected via CoinGecko listings, then verified) and
    the Uniswap V3 SwapRouter / SwapRouter02 addresses (no code
    deployed at the standard addresses on Avalanche, so they are not
    listed for that chain). Added 2026-12-06: BRETT on Base (symbol()
    + deployed code verified) and CoW Protocol GPv2Settlement on
    Ethereum, Arbitrum, Base, Optimism and Polygon (deployed code
    verified on all five — 16,165 bytes, identical; CoW docs list the
    same address on all five chains). Two from-memory addresses were
    caught by verification and NOT used: a truncated CoW address and a
    truncated BRETT address both failed the RPC's length check, and the
    correct ones were taken from CoW's docs and the CoinGecko registry
    instead — never add an address from memory without an on-chain check.
    Added 2026-12-07: Uniswap Universal Router as a spender on
    Ethereum, BSC, Arbitrum, Polygon, Base and Optimism (deployed code
    verified on all six — 17,958 bytes, identical; Uniswap docs list
    the same address on all six chains) and cbBTC on Base (deployed
    code 1,550 bytes, symbol() "cbBTC", decimals() 8; address taken
    from the CoinGecko coinbase-wrapped-btc listing after a
    from-memory cbBTC address turned out 2 hex chars short — the RPC
    rejected it with "hex string has length 38, want 40" — and was
    NOT used).
    Added 2026-12-08: 1inch Aggregation Router v6 as a spender on
    Ethereum, BSC, Arbitrum, Polygon, Base, Optimism and Avalanche
    (deployed code verified on all seven — 24,294 bytes on
    Ethereum/BSC/Arbitrum/Polygon, 24,151 bytes on Base/Optimism,
    24,545 bytes on Avalanche, so the deployments differ slightly in
    bytecode but live at the same documented address; 1inch docs list
    it on all seven chains), USDe on Ethereum (symbol() "USDe",
    decimals() 18) and wstETH on Arbitrum (symbol() "wstETH",
    decimals() 18). A from-memory wstETH address for Optimism was 1
    hex char short (odd-length hex — the RPC rejected it with "odd
    number of digits") and was NOT used; no Optimism wstETH address
    is listed until one is verified from a registry, not memory.
    Added 2026-12-09: wstETH on Optimism (0x1F32b1c2345538c0c6f582fCB022739c4A194Ebb
    — address from Lido docs, deployed-contracts page, Optimism part;
    code 3,296 bytes, symbol() "wstETH", decimals() 18) and wstETH on
    Base (0xc1CBa3fCea344f92D9239c08C0568f6F2F0ee452 — same Lido docs
    page, Base part; code 3,296 bytes, symbol() "wstETH", decimals()
    18), plus Pendle Router V4 as a spender on Ethereum, BSC,
    Arbitrum, Base and Optimism (Pendle docs list RouterV4 at the same
    address on all five; deployed code verified on all five — 287
    bytes, the EIP-2535 diamond proxy, identical; the older RouterV2
    address is not listed). Not on Polygon/Avalanche: no Pendle
    Router deployment verified there.
    Added 2026-12-09: 0x Exchange Proxy as a spender on Ethereum, BSC,
    Arbitrum, Polygon and Base (0x docs / Zenodo top-500 list the same
    address on all five; deployed code verified on all five — 1,229
    bytes on Ethereum, 1,195 bytes on BSC/Arbitrum/Polygon/Base; NOT
    on Optimism — no code at that address there, so it is not listed
    for that chain), plus wstETH
    (0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0 — code 6,492 bytes,
    symbol() "wstETH", decimals() 18) and USDS
    (0xdC035D45d973E3EC169d2276DDab16f1e407384F — code 170 bytes, the
    UUPS proxy, symbol() "USDS", decimals() 18) on Ethereum. Two more
    from-memory addresses were caught by verification and NOT used: a
    0x Exchange Proxy address ending ...ba537 (no code deployed) and a
    USDS address ending ...7EBB8 (no code deployed) — the correct ones
    came from the 0x docs and Sky's developer docs instead.
    Added 2026-12-10: Uniswap V4 PoolManager as a spender on all
    seven chains (Ethereum 0x000000000004444c5dc75cB358380D2e3dE08A90,
    BSC 0x28e2Ea090877bF75740558f6BFB36A5ffeE9e9dF, Arbitrum
    0x360E68faCcca8cA495c1B759Fd9EEe466db9FB32, Polygon
    0x67366782805870060151383F4BbFF9daB53e5cD6, Base
    0x498581fF718922c3f8e6A244956aF099B2652b2b, Optimism
    0x9a13F98Cb987694C9F086b1F5eB990EeA8264Ec3, Avalanche
    0x06380C0e0912312B5150364B9DC4542BA0DbBc85 — addresses from the
    docs.eco.com Uniswap V4 deployments page; V4 addresses differ
    per chain, unlike V3. Deployed code verified on all seven —
    24,009 bytes on every chain, identical). V4 holds all pool
    funds in the one PoolManager contract, so V4 swaps and
    liquidity approve tokens to it.
    Added 2026-12-11: Balancer V2 Vault as a spender on all seven
    chains (same address on every chain — docs.eco.com deployments
    pages, Coinbase Balancer plugin docs, balancer-subgraph-v2
    network config; deployed code verified on all seven — 24,512
    bytes on every chain, bytecode hashes differ per chain because
    constructor args such as the WETH address are embedded, as with
    1inch v6). A from-memory Vault address was 1 hex char short
    (39 chars, odd-length hex — the RPC rejected it) and was NOT
    used; the correct address came from the docs. V2 is legacy
    (Balancer v3 exists and v2 was hit by the Nov 2025 Composable
    Stable Pool exploit), but the Vault still holds live approvals,
    so it belongs in the curated list.
    Fixed 2026-12-11: four curated token labels no longer matched
    what symbol() returns on-chain (labels are the fallback when a
    symbol() call fails, and the repo convention is that they match
    on-chain): on Polygon, USDT is now "USDT0" (Tether's USDT0
    migration — symbol() "USDT0", decimals 6) and WMATIC is now
    "WPOL" (MATIC→POL migration — symbol() "WPOL", decimals 18);
    on BSC, CAKE's on-chain symbol is "Cake", and on Arbitrum,
    GMX's is "GMx" (both verified via symbol() + decimals()).
    Arbitrum USDT was also probed: its symbol() returns the
    7-byte stylised "USD₮0" (the ₮ is U+20AE, a stylised T), which
    decode_symbol() deliberately rejects as non-ASCII, so the tool
    keeps the readable curated fallback "USDT" there — no change.
    Added 2026-12-12: LI.FI Diamond as a spender on all seven
    chains (same address on every chain — docs.li.fi Permit &
    Permit2 Approval Flow page lists the Diamond at this address
    for most EVM chains and states the classic approve() flow
    approves tokens to the Diamond; deployed code verified on all
    seven — 5,176 bytes on every chain, bytecode identical except
    on Base, where the hash differs at the same size). LI.FI is a
    bridge/DEX aggregator, so bridging or swapping through it
    leaves a standing approval to the Diamond.
    Added 2026-12-13: CoW Protocol GPv2VaultRelayer as a spender on
    all seven chains (same address on every chain; deployed code
    verified on all seven — 4,590 bytes on every one, bytecode
    identical). The VaultRelayer, not GPv2Settlement, is the
    contract CoW traders actually approve(): the settlement
    contract pulls the sell token through it, so a CoW Swap
    approval sits on the VaultRelayer and was previously missed by
    the curated check (the Settlement entry alone never matched
    it). From-memory candidate addresses probed the same day and
    NOT used (no code deployed on any of the seven chains):
    KyberSwap MetaAggregationRouterV2, Odos Router V2, a SushiSwap
    RouteProcessor and an Across SpokePool guess — all four were
    wrong from memory, which is why every address here is verified
    on-chain before it is listed.
    Added 2026-12-14: KyberSwap MetaAggregationRouterV2, Velora
    (ParaSwap) Augustus V6.2 and Morpho Blue as spenders on all
    seven chains. KyberSwap (same address on every chain — Kyber
    docs / Coinbase KyberSwap plugin docs state the aggregator
    router shares one address and users approve it; deployed code
    verified on all seven — 18,652 bytes, except 18,312 on Base).
    The address probed and rejected on 2026-12-13 was a wrong
    from-memory variant; this one came from the docs. Velora
    Augustus V6.2 (same address on every chain; the router itself
    is the approval spender for market swaps; deployed code
    verified on all seven — 24,562 bytes, except 23,957 on
    Avalanche). Morpho Blue (the singleton lending contract users
    approve when supplying/repaying; addresses from the Morpho
    docs addresses page and DIFFER per chain except
    Ethereum/Base, which share one; deployed code verified on
    all seven — 15,623 bytes on Ethereum/Base, 15,582 on the
    other five, owner() answering on each). The Ethereum/Base
    Morpho address was also probed on the other chains and NOT
    used there: no code on Arbitrum/Polygon/Optimism/Avalanche,
    and on BSC it holds 15,623 bytes of code whose owner() is not
    the Morpho DAO Safe — a lookalike deployment at the famous
    address, not the official BSC Morpho, so code presence alone
    was not treated as identity.
    Added 2026-12-15: Curve Router NG as a spender on all seven
    chains (addresses from Curve's official deployments.json —
    "router-v2" on Ethereum, "router" elsewhere; deployed code
    verified on all seven and version() answering on each:
    1.2.0 on Ethereum, 15,254 bytes; 1.1.0 on the other six —
    12,586 bytes on BSC/Arbitrum/Base, 13,572 on
    Polygon/Avalanche, 13,338 on Optimism; Polygon, Optimism
    and Avalanche share one address), plus the older Ethereum
    Router NG v1.1 (version() "1.1.0", 15,552 bytes) since older
    Curve approvals still sit on it. Across SpokePool as a
    spender on Ethereum, Arbitrum, Polygon, Base and Optimism
    (per-chain addresses; the UUPS proxy users approve when
    bridging through Across — deployed code verified on all
    five, 680 bytes and bytecode identical on every one, and
    owner() on Ethereum is the Across HubPool). NOT on
    BSC/Avalanche: the Ethereum SpokePool address holds no code
    on either, so nothing is listed there until an official
    deployment is verified. Aerodrome Router on Base (the
    chain's main ve(3,3) DEX router users approve for swaps and
    liquidity; deployed code verified, 23,581 bytes) and
    Velodrome V2 Router on Optimism (same role there; deployed
    code verified, 24,479 bytes). Each was also probed on the
    other's chain and holds no code there, so each is listed
    only on its own chain. (A presumed Velodrome Router address
    from memory held no code when probed on 2026-12-04; this
    one came from the velodrome-finance/contracts deployment
    addresses.)
    Added 2026-12-19: SushiSwap Route Processor 5 and Socket
    Gateway as spenders on all seven chains (same address on
    every chain for both). Route Processor 5 is the router
    SushiSwap swaps approve (explorer labels on Arbitrum /
    Polygon / Base; deployed code verified on all seven —
    15,779 bytes, bytecode identical, owner() the same address
    on every chain). Socket Gateway is the Bungee/Socket
    bridge-aggregator entry contract users approve when
    bridging (the contract whose approvals the Jan 2024 route
    exploit drained, so standing approvals to it are exactly
    what this tool should surface; deployed code verified on
    all seven — 24,305 bytes on every chain, bytecode hashes
    differ per chain as constructor args are embedded, owner()
    the same address on every chain). An Odos Router V2
    candidate address (labelled on Arbitrum, 14,721 bytes
    there) held no code on the other six chains, so Odos is
    not listed until its per-chain deployments are verified
    from a registry, not one chain's label.
    Added 2026-12-23: OpenOcean Exchange as a spender on all
    seven chains (same address on every chain — the exchange
    proxy OpenOcean's API docs return as the swap target users
    approve; deployed code verified on all seven — 2,092
    bytes, bytecode identical, on Ethereum/BSC/Arbitrum/
    Polygon/Optimism/Avalanche, 2,161 bytes on Base; owner()
    answering on each, the same owner on the six identical
    deployments and a different one on Base). Odos Router V2's
    Arbitrum-labelled address was re-probed the same day and
    still holds code only on Arbitrum (14,721 bytes), so Odos
    remains unlisted pending per-chain registry verification.
  - "spenders": well-known protocol contracts (name -> address), all
    verified to hold code on-chain 2026-12-02 (Base: 2026-12-03,
    Optimism: 2026-12-04, Avalanche: 2026-12-05).
"""

# Uniswap V3 SwapRouter, same address on Ethereum / BSC / Arbitrum / Polygon
# (docs.eco.com Uniswap V3 deployments; ethereum.org tutorial).
V3_SWAP_ROUTER = "0xE592427A0AEce92De3Edee1F18E0157C05861564"
# Uniswap SwapRouter02, same address on all four chains.
SWAP_ROUTER_02 = "0x68b3465833fb72A70ecDF485E0e4C7bD8665Fc45"
PERMIT2 = "0x000000000022D473030F116dDEE9F6B43aC78BA3"
SEAPORT = "0x00000000000000ADc04C56Bf30aC9d3c0aAF14dC"
# OpenSea's Seaport Conduit — the contract that actually moves NFTs when
# a Seaport order is filled, so NFT holders approve *it*, not Seaport
# itself, via setApprovalForAll. Same address on all chains (OpenSea's
# bug-bounty scope list; seen live as an ApprovalForAll operator).
SEAPORT_CONDUIT = "0x1E0049783F008A0085193E00003D00cd54003c71"
ONE_INCH_V5 = "0x1111111254EEB25477B68fb85Ed929f73A960582"
# 1inch Aggregation Router v6, same address on Ethereum / BSC /
# Arbitrum / Polygon / Base / Optimism / Avalanche (1inch docs,
# deployments page; the router users approve when swapping through
# 1inch since v6).
ONE_INCH_V6 = "0x111111125421cA6dc452d289314280a0f8842A65"
# CoW Protocol GPv2Settlement, same address on Ethereum / Arbitrum /
# Base / Optimism / Polygon (CoW Protocol docs, contracts page; the
# settlement contract users approve when trading on CoW Swap).
COW_SETTLEMENT = "0x9008D19f58AAbD9eD0D60971565AA8510560ab41"
# CoW Protocol GPv2VaultRelayer, same address on Ethereum / BSC /
# Arbitrum / Polygon / Base / Optimism / Avalanche. This is the
# contract CoW traders actually approve(): GPv2Settlement pulls the
# sell token through the VaultRelayer, so the standing allowance
# from a CoW Swap sits here, not on the Settlement contract.
# Deployed code verified 2026-12-13 on all seven chains — 4,590
# bytes on every one, bytecode identical. (GPv2Settlement code is
# also present on BSC/Avalanche at the usual address, 16,165 bytes,
# but it stays unlisted there: the curated entry that matters for
# approvals is the VaultRelayer.)
COW_VAULT_RELAYER = "0xC92E8bdf79f0507f65a392b0ab4667716BFE0110"
# Uniswap Universal Router, same address on Ethereum / BSC / Arbitrum /
# Base / Optimism / Polygon (Uniswap docs, deployments page; the router
# users approve when swapping through the Uniswap web app / wallet).
# NOT on Avalanche: no Uniswap deployment there, same as the V3 routers.
UNIVERSAL_ROUTER = "0x3fC91A3afd70395Cd496C647d5a6CC9D4B2b7FAD"
# Pendle Router V4, same address on Ethereum / BSC / Arbitrum / Base /
# Optimism (Pendle docs, Router Overview + Deployments; the diamond
# proxy users approve when minting/redeeming PT/YT or adding/removing
# liquidity on Pendle — RouterV4 is the current version since Apr 2024;
# the older RouterV2 address is NOT listed).
PENDLE_ROUTER_V4 = "0x888888888889758F76e7103c6CbF23ABbF58F946"
# Uniswap V4 PoolManager — the singleton contract that holds all V4
# pool funds, so V4 swaps/liquidity approve tokens to it (not to a
# per-pool contract). Addresses are DIFFERENT per chain (not
# deterministic like V3): docs.eco.com Uniswap V4 deployments page.
# Deployed code verified 2026-12-10 on all seven chains below —
# 24,009 bytes on every one, identical.
V4_POOL_MANAGER = {
    "ethereum": "0x000000000004444c5dc75cB358380D2e3dE08A90",
    "bsc": "0x28e2Ea090877bF75740558f6BFB36A5ffeE9e9dF",
    "arbitrum": "0x360E68faCcca8cA495c1B759Fd9EEe466db9FB32",
    "polygon": "0x67366782805870060151383F4BbFF9daB53e5cD6",
    "base": "0x498581fF718922c3f8e6A244956aF099B2652b2b",
    "optimism": "0x9a13F98Cb987694C9F086b1F5eB990EeA8264Ec3",
    "avalanche": "0x06380C0e0912312B5150364B9DC4542BA0DbBc85",
}
# 0x Exchange Proxy, same address on Ethereum / BSC / Arbitrum /
# Polygon / Base (0x docs, exchange proxy + deployments page; the
# contract users approve when swapping through 0x-based aggregators).
# NOT on Optimism: no code is deployed at this address there (verified
# 2026-12-09), so it is not listed for that chain.
ZEROEX = "0xDef1C0ded9bec7F1a1670819833240f027b25EfF"
# Balancer V2 Vault, same address on Ethereum / BSC / Arbitrum /
# Polygon / Base / Optimism / Avalanche (docs.eco.com deployments
# pages, Coinbase Balancer plugin docs, balancer-subgraph-v2 network
# config; the single Vault holds every V2 pool's funds, so swaps and
# liquidity joins/exits approve tokens to it directly — plain ERC-20
# allowance, no Permit2). Deployed code verified 2026-12-11 on all
# seven chains — 24,512 bytes on every one (bytecode hashes differ
# per chain, as with 1inch v6: constructor args such as the WETH
# address are embedded). A from-memory address for the Vault was 1
# hex char short (39 chars, odd-length hex — the RPC rejected it
# with "cannot unmarshal hex string of odd length") and was NOT
# used; the correct address came from the docs linked above.
BALANCER_VAULT = "0xBA12222222228d8Ba445958a75a0704d566BF2C8"
# LI.FI Diamond, same address on Ethereum / BSC / Arbitrum / Polygon /
# Base / Optimism / Avalanche (docs.li.fi, Permit & Permit2 Approval
# Flow: the classic approve() flow approves tokens to the Diamond;
# the bridge/DEX aggregator contract users approve when bridging or
# swapping through LI.FI). Deployed code verified 2026-12-12 on all
# seven chains — 5,176 bytes on every one (bytecode identical except
# on Base, where the hash differs at the same size).
LIFI_DIAMOND = "0x1231DEB6f5749EF6cE6943a275A1D3E7486F4EaE"
# KyberSwap MetaAggregationRouterV2, same address on Ethereum / BSC /
# Arbitrum / Polygon / Base / Optimism / Avalanche (Kyber docs,
# aggregator contracts page: all aggregator contracts share the same
# address on every supported chain, and the route-build response's
# routerAddress is the contract users approve). Deployed code
# verified 2026-12-14 on all seven — 18,652 bytes, except 18,312
# on Base (bytecode hashes differ per chain, constructor args such
# as the wrapped-native token are embedded). A wrong from-memory
# variant of this address was probed 2026-12-13, held no code, and
# was not used; this address came from the docs.
KYBER_ROUTER_V2 = "0x6131B5fae19EA4f9D964eAc0408E4408b66337b5"
# Velora (formerly ParaSwap) Augustus V6.2, same address on
# Ethereum / BSC / Arbitrum / Polygon / Base / Optimism /
# Avalanche. For market swaps the Augustus V6.2 router itself is
# the direct approval spender (not a separate transfer proxy).
# Deployed code verified 2026-12-14 on all seven — 24,562 bytes,
# except 23,957 on Avalanche (hashes differ per chain).
VELORA_AUGUSTUS_V62 = "0x6A000F20005980200259B80c5102003040001068"
# Morpho Blue — the singleton lending contract holding every
# isolated market, so supplying, supplying collateral or repaying
# approves the loan/collateral token to it directly. Addresses
# DIFFER per chain (Morpho docs, contract addresses page), except
# Ethereum and Base, which share one. Deployed code verified
# 2026-12-14 on all seven — 15,623 bytes on Ethereum/Base, 15,582
# on BSC/Arbitrum/Polygon/Optimism/Avalanche, owner() answering on
# each (BSC owner is the Morpho DAO Safe from the docs). WARNING:
# the Ethereum/Base address also holds code on BSC (15,623 bytes)
# but its owner() there is not the Morpho DAO Safe and the docs
# list a different BSC address — that BSC contract is a lookalike
# at the famous address and is deliberately NOT listed; on
# Arbitrum/Polygon/Optimism/Avalanche the Ethereum address holds
# no code at all.
MORPHO_BLUE = {
    "ethereum": "0xBBBBBbbBBb9cC5e90e3b3Af64bdAF62C37EEFFCb",
    "bsc": "0x01b0Bd309AA75547f7a37Ad7B1219A898E67a83a",
    "arbitrum": "0x6c247b1F6182318877311737BaC0844bAa518F5e",
    "polygon": "0x1bF0c2541F820E775182832f06c0B7Fc27A25f67",
    "base": "0xBBBBBbbBBb9cC5e90e3b3Af64bdAF62C37EEFFCb",
    "optimism": "0xce95AfbB8EA029495c66020883F87aaE8864AF92",
    "avalanche": "0x895383274303AA19fe978AFB4Ac55C7f094f982C",
}
# Curve Router NG — the router users approve when swapping through
# Curve's frontend (multi-pool routes pull the input token through
# it). Addresses from Curve's official deployments.json
# (docs.curve.finance): "router-v2" on Ethereum, "router" on the
# other chains; they DIFFER per chain except Polygon / Optimism /
# Avalanche, which share one. Deployed code verified 2026-12-15 on
# all seven, with version() answering on each — 1.2.0 on Ethereum
# (15,254 bytes), 1.1.0 on BSC/Arbitrum/Base (12,586 bytes),
# Polygon/Avalanche (13,572 bytes) and Optimism (13,338 bytes).
CURVE_ROUTER_NG = {
    "ethereum": "0x45312ea0eFf7E09C83CBE249fa1d7598c4C8cd4e",
    "bsc": "0xA72C85C258A81761433B4e8da60505Fe3Dd551CC",
    "arbitrum": "0x2191718CD32d02B8E60BAdFFeA33E4B5DD9A0A0D",
    "polygon": "0x0DCDED3545D565bA3B19E683431381007245d983",
    "base": "0x4f37A9d177470499A2dD084621020b023fcffc1F",
    "optimism": "0x0DCDED3545D565bA3B19E683431381007245d983",
    "avalanche": "0x0DCDED3545D565bA3B19E683431381007245d983",
}
# Older Curve Router NG v1.1 on Ethereum (deployments.json
# "router-v1"; version() "1.1.0", 15,552 bytes verified
# 2026-12-15). Superseded by the v1.2 router above, but standing
# approvals from earlier Curve swaps still sit on it.
CURVE_ROUTER_NG_V1_ETH = "0x16C6521Dff6baB339122a0FE25a9116693265353"
# Across SpokePool — the per-chain UUPS proxy users approve when
# depositing into the Across bridge (the deposit pulls the input
# token through it). Addresses DIFFER per chain. Deployed code
# verified 2026-12-15 on Ethereum / Arbitrum / Polygon / Base /
# Optimism — 680 bytes, bytecode identical on all five, and
# owner() on Ethereum is the Across HubPool
# (0xc186fa914353c44b2e33ebe05f21846f1048beda). NOT on
# BSC/Avalanche: the Ethereum address holds no code on either
# (probed 2026-12-15), so nothing is listed there.
ACROSS_SPOKE_POOL = {
    "ethereum": "0x5c7bcd6e7de5423a257d81b442095a1a6ced35c5",
    "arbitrum": "0xe35e9842fceaca96570b734083f4a58e8f7c5f2a",
    "polygon": "0x9295ee1d8c5b022be115a2ad3c30c72e34e7f096",
    "base": "0x09aea4b2242abc8bb4bb78d537a67a245a7bec64",
    "optimism": "0x6f26bf09b1c792e3228e5467807a900a503c0281",
}
# Aerodrome Router (Base only) — Base's main ve(3,3) DEX; swaps
# and liquidity adds approve tokens to this router (Coinbase
# Aerodrome plugin docs / aerodrome-finance/contracts). Deployed
# code verified 2026-12-15 — 23,581 bytes. No code at this
# address on Optimism (probed the same day).
AERODROME_ROUTER = "0xcF77a3Ba9A5CA399B7c97c74d54e5b1Beb874E43"
# Velodrome V2 Router (Optimism only) — Optimism's main ve(3,3)
# DEX, same role as Aerodrome on Base (velodrome-finance/contracts
# deployment-addresses/optimism.json). Deployed code verified
# 2026-12-15 — 24,479 bytes. No code at this address on Base
# (probed the same day). A presumed Velodrome Router address from
# memory held no code when probed on 2026-12-04 and was not used.
VELODROME_ROUTER = "0xa062aE8A9c5e11aaA026fc2670B0D65cCc8B2858"
# SushiSwap Route Processor 5, same address on Ethereum / BSC /
# Arbitrum / Polygon / Base / Optimism / Avalanche — the router
# SushiSwap swaps approve (explorer-labelled "SushiSwap: Route
# Processor 5" / "Sushi: Route Processor 5.0.0"). Deployed code
# verified 2026-12-19 on all seven — 15,779 bytes, bytecode
# identical, owner() 0x282607716d9b4fdd0b094d5864fac56313f5e665
# on every chain.
SUSHI_ROUTE_PROCESSOR_5 = "0xf2614A233c7C3e7f08b1F887Ba133a13f1eb2c55"
# Socket Gateway, same address on Ethereum / BSC / Arbitrum /
# Polygon / Base / Optimism / Avalanche — the Bungee/Socket
# bridge-aggregator entry contract; bridging through Socket
# approves the input token to the Gateway (its standing
# approvals were drained by the Jan 2024 route exploit, which
# is why it belongs in a curated approval list). Deployed code
# verified 2026-12-19 on all seven — 24,305 bytes on every
# chain (hashes differ, constructor args embedded), owner()
# 0xb0bbff6311b7f245761a7846f3ce7b1b100c1836 on every chain.
SOCKET_GATEWAY = "0x3a23F943181408EAC424116Af7b7790c94Cb97a5"
# OpenOcean Exchange (proxy), same address on Ethereum / BSC /
# Arbitrum / Polygon / Base / Optimism / Avalanche — the DEX
# aggregator exchange contract OpenOcean's API docs return as
# the swap target, so swapping through OpenOcean approves the
# input token to it. Deployed code verified 2026-12-23 on all
# seven — 2,092 bytes, bytecode identical, except Base at
# 2,161 bytes; owner() answers on each (same owner on the six
# identical deployments, a different owner on Base).
OPENOCEAN_EXCHANGE = "0x6352a56caadC4F1E25CD6c75970Fa768A3304e64"

CHAINS = {
    "ethereum": {
        "name": "Ethereum",
        "chain_id": 1,
        "explorer": "https://etherscan.io",
        "block_time_s": 12,
        "rpcs": [
            "https://ethereum.publicnode.com",
            "https://eth.drpc.org",
        ],
        "logs_rpcs": ["https://eth.drpc.org"],
        "logs_chunk": 100,
        "tokens": [
            ("USDT", "0xdAC17F958D2ee523a2206206994597C13D831ec7"),
            ("USDC", "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"),
            ("DAI", "0x6B175474E89094C44Da98b954EedeAC495271d0F"),
            ("WETH", "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"),
            ("WBTC", "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599"),
            ("UNI", "0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984"),
            ("LINK", "0x514910771AF9Ca656af840dff83E8264EcF986CA"),
            ("AAVE", "0x7Fc66500c84A76Ad7e9c93437bFc5Ac33E2DDaE9"),
            ("MKR", "0x9f8F72aA9304c8B593d555F12eF6589cC3A579A2"),
            ("LDO", "0x5A98FcBEA516Cf06857215779Fd812CA3beF1B32"),
            ("SHIB", "0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE"),
            ("PEPE", "0x6982508145454Ce325dDbE47a25d4ec3d2311933"),
            ("stETH", "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"),
            ("USDe", "0x4c9EDD5852cd905f086C759E8383e09bff1E68b3"),
            ("wstETH", "0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0"),
            ("USDS", "0xdC035D45d973E3EC169d2276DDab16f1e407384F"),
            ("SNX", "0xC011a73ee8576Fb46F5E1c5751cA3B9Fe0af2a6F"),
        ],
        "spenders": {
            "Uniswap V2 Router": "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D",
            "Uniswap V3 SwapRouter": V3_SWAP_ROUTER,
            "Uniswap SwapRouter02": SWAP_ROUTER_02,
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "CoW Protocol Settlement": COW_SETTLEMENT,
            "Uniswap Universal Router": UNIVERSAL_ROUTER,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["ethereum"],
            "Pendle Router V4": PENDLE_ROUTER_V4,
            "0x Exchange Proxy": ZEROEX,
            "Aave V3 Pool": "0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["ethereum"],
            "Curve Router NG": CURVE_ROUTER_NG["ethereum"],
            "Curve Router NG v1.1": CURVE_ROUTER_NG_V1_ETH,
            "Across SpokePool": ACROSS_SPOKE_POOL["ethereum"],
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
    "bsc": {
        "name": "BNB Smart Chain",
        "chain_id": 56,
        "explorer": "https://bscscan.com",
        "block_time_s": 3,
        "rpcs": [
            "https://bsc-dataseed.binance.org",
            "https://bsc.drpc.org",
        ],
        "logs_rpcs": ["https://bsc.drpc.org"],
        "logs_chunk": 100,
        "tokens": [
            ("USDT", "0x55d398326f99059fF775485246999027B3197955"),
            ("USDC", "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d"),
            ("WBNB", "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c"),
            ("Cake", "0x0E09FaBB73Bd3Ade0a17ECC321fD13a19e81cE82"),
            ("ETH", "0x2170Ed0880ac9A755fd29B2688956BD959F933F8"),
            ("BTCB", "0x7130d2A12B9BCbFAe4f2634d864A1Ee1Ce3Ead9c"),
            ("ADA", "0x3EE2200Efb3400fAbB9AacF31297cBdD1d435D47"),
        ],
        "spenders": {
            "PancakeSwap V2 Router": "0x10ED43C718714eb63d5aA57B78B54704E256024E",
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "Uniswap Universal Router": UNIVERSAL_ROUTER,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["bsc"],
            "Pendle Router V4": PENDLE_ROUTER_V4,
            "0x Exchange Proxy": ZEROEX,
            "Venus Comptroller": "0xfD36E2c2a6789Db23113685031d7F16329158384",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["bsc"],
            "Curve Router NG": CURVE_ROUTER_NG["bsc"],
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
    "arbitrum": {
        "name": "Arbitrum One",
        "chain_id": 42161,
        "explorer": "https://arbiscan.io",
        "block_time_s": 1,
        "rpcs": [
            "https://arb1.arbitrum.io/rpc",
            "https://arbitrum.publicnode.com",
        ],
        "logs_rpcs": ["https://arb1.arbitrum.io/rpc"],
        "logs_chunk": 1000,
        "tokens": [
            ("USDC", "0xaf88d065e77c8cC2239327C5EDb3A432268e5831"),
            ("USDT", "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9"),
            ("WETH", "0x82af49447d8a07e3bd95bd0d56f35241523fbab1"),
            ("ARB", "0x912CE59144191C1204E64559FE8253a0e49E6548"),
            ("WBTC", "0x2f2a2543b76a4166549f7aab2e75bef0aefc5b0f"),
            ("DAI", "0xDA10009cBd5D07dd0CeCc66161FC93D7c9000da1"),
            ("LINK", "0xf97f4df75117a78c1a5a0dbb814af92458539fb4"),
            ("UNI", "0xfa7f8980b0f1e64a2062791cc3b0871572f1f7f0"),
            ("GMx", "0xcef8a7008310a15b1b1489d88b0e6fe51329b05a"),
            ("MAGIC", "0x2c852d3334188be136bfc540ef2bb8c37b590bad"),
            ("wstETH", "0x5979D7b546E38E414F7E9822514be443A4800529"),
        ],
        "spenders": {
            "Uniswap V3 SwapRouter": V3_SWAP_ROUTER,
            "Uniswap SwapRouter02": SWAP_ROUTER_02,
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "CoW Protocol Settlement": COW_SETTLEMENT,
            "Uniswap Universal Router": UNIVERSAL_ROUTER,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["arbitrum"],
            "Pendle Router V4": PENDLE_ROUTER_V4,
            "0x Exchange Proxy": ZEROEX,
            "Aave V3 Pool": "0x794a61358D6845594F94dc1DB02A252b5b4814aD",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["arbitrum"],
            "Curve Router NG": CURVE_ROUTER_NG["arbitrum"],
            "Across SpokePool": ACROSS_SPOKE_POOL["arbitrum"],
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
    "polygon": {
        "name": "Polygon",
        "chain_id": 137,
        "explorer": "https://polygonscan.com",
        "block_time_s": 2,
        "rpcs": [
            "https://polygon.publicnode.com",
            "https://polygon.drpc.org",
        ],
        "logs_rpcs": ["https://polygon.drpc.org"],
        "logs_chunk": 100,
        "tokens": [
            ("USDC", "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359"),
            ("USDT0", "0xc2132D05D31c914a87C6611C10748AEb04B58e8F"),
            ("WETH", "0x7ceB23fD6bC0adD59E62ac25578270cFf1b9f619"),
            ("WPOL", "0x0d500B1d8E8eF31E21C99d1Db9A6444d3ADf1270"),
            ("DAI", "0x8f3Cf7ad23Cd3CaDbD9735AFf958023239c6A063"),
            ("WBTC", "0x1bfd67037b42cf73acf2047067bd4f2c47d9bfd6"),
            ("LINK", "0x53e0bca35ec356bd5dddfebbd1fc0fd03fabad39"),
            ("UNI", "0xb33EaAd8d922B1083446DC23f610c2567fB5180f"),
            ("AAVE", "0xd6df932a45c0f255f85145f286ea0b292b21c90b"),
            ("QUICK", "0xb5c064f955d8e7f38fe0460c556a72987494ee17"),
        ],
        "spenders": {
            "Uniswap V3 SwapRouter": V3_SWAP_ROUTER,
            "Uniswap SwapRouter02": SWAP_ROUTER_02,
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "QuickSwap Router": "0xa5E0829CaCEd8fFDD4De3c43696c57F7D7A678ff",
            "CoW Protocol Settlement": COW_SETTLEMENT,
            "Uniswap Universal Router": UNIVERSAL_ROUTER,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["polygon"],
            "0x Exchange Proxy": ZEROEX,
            "Aave V3 Pool": "0x794a61358D6845594F94dc1DB02A252b5b4814aD",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["polygon"],
            "Curve Router NG": CURVE_ROUTER_NG["polygon"],
            "Across SpokePool": ACROSS_SPOKE_POOL["polygon"],
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
    "base": {
        "name": "Base",
        "chain_id": 8453,
        "explorer": "https://basescan.org",
        "block_time_s": 2,
        "rpcs": [
            "https://mainnet.base.org",
            "https://base.drpc.org",
        ],
        "logs_rpcs": ["https://base.drpc.org"],
        "logs_chunk": 100,
        "tokens": [
            ("USDC", "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"),
            ("WETH", "0x4200000000000000000000000000000000000006"),
            ("DAI", "0x50c5725949A6F0c72E6C4a641F24049A917DB0Cb"),
            ("cbETH", "0x2Ae3F1Ec7F1F5012CFEab0185bfc7aa3cf0DEc22"),
            ("AERO", "0x940181a94A35A4569E4529A3CDFB74e38FD98631"),
            ("USDbC", "0xD9aAEc86B65D86f6A7B5B1b0c42FFA531710b6CA"),
            ("BRETT", "0x532f27101965dd16442E59d40670FaF5eBB142E4"),
            ("cbBTC", "0xcbB7C0000aB88B473b1f5aFd9ef808440eed33bf"),
            ("wstETH", "0xc1CBa3fCea344f92D9239c08C0568f6F2F0ee452"),
        ],
        "spenders": {
            "Uniswap V3 SwapRouter": V3_SWAP_ROUTER,
            "Uniswap SwapRouter02": SWAP_ROUTER_02,
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "CoW Protocol Settlement": COW_SETTLEMENT,
            "Uniswap Universal Router": UNIVERSAL_ROUTER,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["base"],
            "Pendle Router V4": PENDLE_ROUTER_V4,
            "0x Exchange Proxy": ZEROEX,
            "Aave V3 Pool": "0xA238Dd80C259a72e81d7e4664a9801593F98d1c5",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["base"],
            "Curve Router NG": CURVE_ROUTER_NG["base"],
            "Across SpokePool": ACROSS_SPOKE_POOL["base"],
            "Aerodrome Router": AERODROME_ROUTER,
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
    "optimism": {
        "name": "Optimism",
        "chain_id": 10,
        "explorer": "https://optimistic.etherscan.io",
        "block_time_s": 2,
        "rpcs": [
            "https://mainnet.optimism.io",
            "https://optimism.publicnode.com",
        ],
        "logs_rpcs": ["https://optimism.drpc.org"],
        "logs_chunk": 100,
        "tokens": [
            ("USDC", "0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85"),
            ("USDT", "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58"),
            ("WETH", "0x4200000000000000000000000000000000000006"),
            ("DAI", "0xDA10009cBd5D07dd0CeCc66161FC93D7c9000da1"),
            ("OP", "0x4200000000000000000000000000000000000042"),
            ("WBTC", "0x68f180fcCe6836688e9084f035309E29Bf0A2095"),
            ("LINK", "0x350a791Bfc2C21F9Ed5d10980Dad2e2638ffa7f6"),
            ("wstETH", "0x1F32b1c2345538c0c6f582fCB022739c4A194Ebb"),
        ],
        "spenders": {
            "Uniswap V3 SwapRouter": V3_SWAP_ROUTER,
            "Uniswap SwapRouter02": SWAP_ROUTER_02,
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "CoW Protocol Settlement": COW_SETTLEMENT,
            "Uniswap Universal Router": UNIVERSAL_ROUTER,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["optimism"],
            "Pendle Router V4": PENDLE_ROUTER_V4,
            "Aave V3 Pool": "0x794a61358D6845594F94dc1DB02A252b5b4814aD",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["optimism"],
            "Curve Router NG": CURVE_ROUTER_NG["optimism"],
            "Across SpokePool": ACROSS_SPOKE_POOL["optimism"],
            "Velodrome V2 Router": VELODROME_ROUTER,
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
    "avalanche": {
        "name": "Avalanche C-Chain",
        "chain_id": 43114,
        "explorer": "https://snowtrace.io",
        "block_time_s": 2,
        "rpcs": [
            "https://api.avax.network/ext/bc/C/rpc",
            "https://avalanche.publicnode.com",
        ],
        "logs_rpcs": ["https://api.avax.network/ext/bc/C/rpc"],
        "logs_chunk": 100,
        # Bridged tokens keep their ".e" on-chain symbols (WETH.e,
        # DAI.e, WBTC.e, LINK.e) and Tether's is "USDt" — the curated
        # labels below match what symbol() returns on-chain.
        "tokens": [
            ("USDC", "0xb97ef9ef8734c71904d8002f8b6bc66dd9c48a6e"),
            ("USDt", "0x9702230A8Ea53601f5cD2dc00fDBc13d4dF4A8c7"),
            ("WETH.e", "0x49D5c2BdFfac6CE2BFdB6640F4F80f226bc10bAB"),
            ("WAVAX", "0xB31f66AA3C1e785363F0875A1B74E27b85FD66c7"),
            ("DAI.e", "0xd586E7F844cEa2F87f50152665BCBC2C279D8d70"),
            ("WBTC.e", "0x50b7545627a5162F82A992c33B87aDc75187B218"),
            ("LINK.e", "0x5947bb275c521040051d82396192181b413227a3"),
            ("JOE", "0x6e84a6216ea6dacc71ee8e6b0a5b7322eebc0fdd"),
            ("GMX", "0x62edc0692BD897D2295872a9FFCac5425011c661"),
        ],
        "spenders": {
            # No Uniswap V3 SwapRouter / SwapRouter02 here: no code is
            # deployed at the standard addresses on Avalanche.
            "Uniswap Permit2": PERMIT2,
            "OpenSea Seaport": SEAPORT,
            "OpenSea Seaport Conduit": SEAPORT_CONDUIT,
            "1inch v5 Router": ONE_INCH_V5,
            "1inch Aggregation Router v6": ONE_INCH_V6,
            "Uniswap V4 PoolManager": V4_POOL_MANAGER["avalanche"],
            "Trader Joe LBRouter v2.1":
                "0xb4315e873dBcf96Ffd0acd8EA43f689D8c20fB30",
            "Aave V3 Pool": "0x794a61358D6845594F94dc1DB02A252b5b4814aD",
            "Pangolin Router":
                "0xE54Ca86531e17Ef3616d22Ca28b0D458b6C89106",
            "Balancer V2 Vault": BALANCER_VAULT,
            "LI.FI Diamond": LIFI_DIAMOND,
            "CoW Protocol VaultRelayer": COW_VAULT_RELAYER,
            "KyberSwap MetaAggregationRouterV2": KYBER_ROUTER_V2,
            "Velora Augustus V6.2": VELORA_AUGUSTUS_V62,
            "Morpho Blue": MORPHO_BLUE["avalanche"],
            "Curve Router NG": CURVE_ROUTER_NG["avalanche"],
            "SushiSwap Route Processor 5": SUSHI_ROUTE_PROCESSOR_5,
            "Socket Gateway": SOCKET_GATEWAY,
            "OpenOcean Exchange": OPENOCEAN_EXCHANGE,
        },
    },
}

# keccak256("Approval(address,address,uint256)")
APPROVAL_TOPIC0 = (
    "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925"
)
# keccak256("ApprovalForAll(address,address,bool)") — ERC-721 operator
# approvals. Verified by computing keccak256 locally (the same code
# reproduces the known Approval and Transfer topic hashes).
APPROVAL_FOR_ALL_TOPIC0 = (
    "0x17307eab39ab6107e8899845ad3d59bd9653f200f220920489ca2b5937696c31"
)
MAX_UINT256 = 2**256 - 1
