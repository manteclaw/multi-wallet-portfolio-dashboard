# multi-wallet-portfolio-dashboard

A config-driven overview of any set of wallets on **Base**: native ETH
balance, ERC-20 balances, and a gas-sufficiency status per wallet, with an
optional JSON export for cron jobs and scripts.

No third-party packages and no API key — balances are read with raw
JSON-RPC (`eth_getBalance` + `eth_call`) over the standard library against
any Base RPC endpoint you configure.

## Install

Python 3.9+, standard library only. Nothing to install.

## Configure

Copy the example and put **your own** wallets in it — no addresses are
built into the script:

```bash
cp wallets.example.json wallets.json
```

```json
{
  "rpc": "https://mainnet.base.org",
  "wallets": [
    {
      "name": "Treasury",
      "address": "0xYourWalletAddressHere000000000000000000",
      "note": "what this wallet is for",
      "tokens": ["0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"]
    }
  ]
}
```

- `rpc` — any Base JSON-RPC endpoint (a public endpoint works; a private
  provider URL is faster under cron load).
- `wallets[].tokens` — ERC-20 contract addresses to report per wallet
  (the example lists USDC on Base). Symbol and decimals are read from the
  contracts themselves.

## Usage

```bash
python3 portfolio_dashboard.py --config wallets.json
python3 portfolio_dashboard.py --config wallets.json --export snapshot.json
python3 portfolio_dashboard.py --config wallets.json --quiet --export snapshot.json
```

Sample output:

```
Multi-Wallet Dashboard | 2026-01-01 00:00:00 UTC
======================================================================
Wallet               Address               ETH        Gas Note
----------------------------------------------------------------------
Treasury             0x1234...5678      0.250000         OK main wallet
                                  USDC:1250.00
----------------------------------------------------------------------
TOTAL ETH                             0.250000
All wallets have sufficient gas
```

Gas status thresholds (ETH balance): `CRITICAL` < 0.001, `LOW` < 0.005,
otherwise `OK`; a failed read shows `ERROR`.

## Limits

- Base only (the RPC calls are chain-agnostic, but the example config and
  token addresses are Base).
- Read-only: it never signs or sends anything.
- Balances are floats — fine for a dashboard, not for accounting.
- A wallet whose RPC read fails shows `ERROR`/0 rather than aborting the
  whole run, so check the gas column before trusting a zero.

## Tests

```bash
python3 test_portfolio_dashboard.py   # offline, uses a fake RPC
```

## License

MIT — see `LICENSE`.

---
<!-- manteclaw-funnel -->
**More from Manteclaw:** free MCP server with 100 tools (no API key) — add `https://manteclaw-mcp-lite.fly.dev/mcp` to your MCP client. Paid per-call x402 APIs (signed receipts, five chains): https://manteclaw-x402.fly.dev/ · Offline dev-tool bundles: [Signatures, Hashes & Encoding Toolkit](https://payhip.com/b/jqvT4) and more at https://payhip.com/Manteclaw
