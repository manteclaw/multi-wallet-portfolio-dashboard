#!/usr/bin/env python3
"""Self-tests for portfolio_dashboard.py — all offline (fake RPC)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import portfolio_dashboard as pd


class FakeRpc:
    """Stands in for Rpc: 1 ETH native, token balance 25.5 with 6 decimals."""

    def eth_balance(self, address):
        return 1.0

    def token_balance(self, wallet, token):
        return 25.5, "USDC"


def test_is_address():
    assert pd.is_address("0x" + "a" * 40)
    assert not pd.is_address("0x123")
    assert not pd.is_address("not-an-address")
    assert not pd.is_address("")


def test_encode_balance_of():
    data = pd.encode_balance_of("0x0000000000000000000000000000000000000001")
    assert data.startswith("0x70a08231")
    assert len(data) == 2 + 8 + 64
    assert data.endswith("0" * 63 + "1")


def test_decode_uint256():
    assert pd.decode_uint256("0x0") == 0
    assert pd.decode_uint256("0x") == 0
    assert pd.decode_uint256("0x" + "0" * 63 + "1") == 1


def test_decode_string():
    # ABI string "USDC": offset 32, length 4, bytes
    raw = (32).to_bytes(32, "big") + (4).to_bytes(32, "big") + b"USDC" + b"\x00" * 28
    assert pd.decode_string("0x" + raw.hex()) == "USDC"
    assert pd.decode_string("0x") == ""


def test_gas_status_thresholds():
    assert pd.gas_status(-1.0) == "ERROR"
    assert pd.gas_status(0.0) == "CRITICAL"
    assert pd.gas_status(0.0009) == "CRITICAL"
    assert pd.gas_status(0.002) == "LOW"
    assert pd.gas_status(0.01) == "OK"


def test_fmt_addr():
    assert pd.fmt_addr("0x1234567890abcdef1234567890abcdef12345678") == "0x1234...5678"
    assert pd.fmt_addr("") == "unknown"


def test_load_config_ok():
    cfg = {"rpc": "https://example.invalid",
           "wallets": [{"name": "A", "address": "0x" + "1" * 40, "tokens": []}]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cfg, f)
        path = f.name
    loaded = pd.load_config(path)
    assert loaded["rpc"] == "https://example.invalid"
    assert loaded["wallets"][0]["name"] == "A"


def test_load_config_rejects_bad_address():
    cfg = {"wallets": [{"name": "A", "address": "0xZZZ", "tokens": []}]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cfg, f)
        path = f.name
    try:
        pd.load_config(path)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_collect_with_fake_rpc():
    config = {"rpc": "unused",
              "wallets": [{"name": "A", "address": "0x" + "1" * 40,
                           "tokens": ["0x" + "2" * 40], "note": "n"}]}
    report = pd.collect(config, rpc=FakeRpc())
    w = report["wallets"]["A"]
    assert w["eth"] == 1.0 and w["gas_status"] == "OK"
    assert w["tokens"] == {"USDC": 25.5}
    assert report["total_eth"] == 1.0
    assert "A" in pd.render(report)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
