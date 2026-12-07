#!/usr/bin/env python3
"""
Multi-Wallet Portfolio Dashboard (Base)
=======================================
Config-driven overview of any set of wallets on Base: native ETH balance,
ERC-20 balances, and a gas-sufficiency status per wallet. Optional JSON
export for cron / scripting.

No third-party packages and no API key: balances are read with raw
JSON-RPC (eth_getBalance + eth_call) over urllib against any Base RPC
endpoint you configure.

Usage:
    python3 portfolio_dashboard.py --config wallets.json
    python3 portfolio_dashboard.py --config wallets.json --export out.json
    python3 portfolio_dashboard.py --config wallets.json --quiet --export out.json

Config format: see wallets.example.json. Wallet addresses come ONLY from
your config file — none are built into this script.
"""

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_RPC = "https://mainnet.base.org"
ZERO_ADDRESS = "0x" + "0" * 40

# ERC-20 function selectors
SEL_BALANCE_OF = "0x70a08231"
SEL_DECIMALS = "0x313ce567"
SEL_SYMBOL = "0x95d89b41"


# --- Config -------------------------------------------------------------------

def is_address(value):
    if not isinstance(value, str):
        return False
    if len(value) != 42 or not value.startswith("0x"):
        return False
    try:
        int(value[2:], 16)
    except ValueError:
        return False
    return True


def load_config(path):
    """Load and validate a dashboard config. Raises ValueError on problems."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    wallets = data.get("wallets")
    if not isinstance(wallets, list) or not wallets:
        raise ValueError("config must contain a non-empty 'wallets' list")
    for w in wallets:
        if not w.get("name"):
            raise ValueError("every wallet needs a 'name'")
        if not is_address(w.get("address", "")):
            raise ValueError(f"wallet {w.get('name')!r} has an invalid address")
        for tok in w.get("tokens", []):
            if not is_address(tok):
                raise ValueError(f"wallet {w['name']!r} lists an invalid token address: {tok!r}")
    return {
        "rpc": data.get("rpc", DEFAULT_RPC),
        "wallets": wallets,
    }


# --- Minimal ABI helpers -------------------------------------------------------

def encode_balance_of(address):
    """ABI-encode a balanceOf(address) call."""
    return SEL_BALANCE_OF + address[2:].lower().rjust(64, "0")


def decode_uint256(hexdata):
    if not hexdata or hexdata == "0x":
        return 0
    return int(hexdata, 16)


def decode_string(hexdata):
    """Decode an ABI-encoded string return (offset, length, bytes)."""
    if not hexdata or hexdata == "0x":
        return ""
    raw = bytes.fromhex(hexdata[2:])
    if len(raw) < 64:
        return ""
    length = int.from_bytes(raw[32:64], "big")
    return raw[64:64 + length].decode("utf-8", errors="replace")


# --- JSON-RPC ------------------------------------------------------------------

class Rpc:
    def __init__(self, url, timeout=20):
        self.url = url
        self.timeout = timeout
        self._id = 0

    def call(self, method, params):
        self._id += 1
        payload = json.dumps({
            "jsonrpc": "2.0", "id": self._id, "method": method, "params": params,
        }).encode()
        req = urllib.request.Request(self.url, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read())
        if "error" in body:
            raise RuntimeError(f"RPC error: {body['error']}")
        return body["result"]

    def eth_balance(self, address):
        """ETH balance in ether (float), or -1.0 on error."""
        try:
            wei = decode_uint256(self.call("eth_getBalance", [address, "latest"]))
            return wei / 10 ** 18
        except Exception:
            return -1.0

    def eth_call(self, to, data):
        return self.call("eth_call", [{"to": to, "data": data}, "latest"])

    def token_balance(self, wallet, token):
        """(balance_float, symbol) for an ERC-20, or (0.0, '') on error."""
        try:
            raw = decode_uint256(self.eth_call(token, encode_balance_of(wallet)))
            decimals = decode_uint256(self.eth_call(token, SEL_DECIMALS))
            symbol = decode_string(self.eth_call(token, SEL_SYMBOL))
            return raw / (10 ** decimals), symbol
        except Exception:
            return 0.0, ""


# --- Presentation ---------------------------------------------------------------

def gas_status(eth_bal):
    if eth_bal < 0:
        return "ERROR"
    if eth_bal < 0.001:
        return "CRITICAL"
    if eth_bal < 0.005:
        return "LOW"
    return "OK"


def fmt_addr(addr):
    if not addr:
        return "unknown"
    return f"{addr[:6]}...{addr[-4:]}"


def collect(config, rpc=None):
    """Fetch balances for every wallet in the config."""
    rpc = rpc or Rpc(config["rpc"])
    results = {}
    total_eth = 0.0
    for w in config["wallets"]:
        addr = w["address"]
        eth = rpc.eth_balance(addr)
        tokens = {}
        for token in w.get("tokens", []):
            if token.lower() == ZERO_ADDRESS:
                continue
            bal, symbol = rpc.token_balance(addr, token)
            tokens[symbol or token] = bal
        results[w["name"]] = {
            "address": addr,
            "eth": eth,
            "gas_status": gas_status(eth),
            "tokens": tokens,
            "note": w.get("note", ""),
        }
        if eth > 0:
            total_eth += eth
    return {"total_eth": total_eth, "wallets": results}


def render(report):
    lines = [f"Multi-Wallet Dashboard | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
             "=" * 70,
             f"{'Wallet':20s} {'Address':14s} {'ETH':>12s} {'Gas':>10s} Note",
             "-" * 70]
    for name, r in report["wallets"].items():
        eth_str = f"{r['eth']:.6f}" if r["eth"] >= 0 else "ERROR"
        lines.append(f"{name:20s} {fmt_addr(r['address']):14s} {eth_str:>12s} "
                     f"{r['gas_status']:>10s} {r['note']}")
        if r["tokens"]:
            tok_str = ", ".join(f"{k}:{v:.2f}" for k, v in r["tokens"].items())
            lines.append(f"{'':20s} {'':14s} {'':>12s} {'':>10s} {tok_str}")
    lines.append("-" * 70)
    lines.append(f"{'TOTAL ETH':20s} {'':14s} {report['total_eth']:>12.6f}")
    low = [n for n, r in report["wallets"].items() if r["gas_status"] in ("CRITICAL", "LOW")]
    lines.append(f"LOW GAS WALLETS: {', '.join(low)}" if low else "All wallets have sufficient gas")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Config-driven multi-wallet balance dashboard for Base.")
    parser.add_argument("--config", required=True, help="Path to the wallets JSON config")
    parser.add_argument("--export", help="Also write the report as JSON to this path")
    parser.add_argument("--quiet", action="store_true", help="No terminal table (export only)")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"Config error: {e}")
        return 1

    report = collect(config)
    report["checked_at"] = datetime.now(timezone.utc).isoformat()

    if not args.quiet:
        print(render(report))
    if args.export:
        Path(args.export).write_text(json.dumps(report, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"Exported to {args.export}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
