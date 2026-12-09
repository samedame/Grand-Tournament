"""Offline tests for the Alpaca fallback in src/quotes.py (no network). Run: python src/test_quotes_alpaca.py"""
import os, sys, tempfile
from datetime import date
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quotes as q
import tradier_alpaca

q.LEDGER = os.path.join(tempfile.mkdtemp(), "quotes.csv")
CHAIN = [{"symbol": "SPY261127C00720000", "strike": 720, "option_type": "call", "expiration_date": "2026-11-27", "bid": 3.0,
          "ask": 3.1, "greeks": {"delta": 0.31, "mid_iv": 0.2}, "source": "alpaca-indicative"},
         {"symbol": "SPY261127C00700000", "strike": 700, "option_type": "call", "expiration_date": "2026-11-27", "bid": 12.0,
          "ask": 12.2, "greeks": {"delta": 0.8, "mid_iv": 0.2}, "source": "alpaca-indicative"}]
calls = []


def emu(path, params):
    calls.append(path)
    if path.endswith("expirations"):
        return {"expirations": {"date": ["2026-11-20", "2026-11-27"]}}
    if path.endswith("chains"):
        return {"options": {"option": CHAIN}}
    return {"quotes": {"quote": {"symbol": params["symbols"], "last": 715.0}}}


ALP = {"ALPACA_API_KEY_ID": "PK", "ALPACA_API_SECRET_KEY": "s", "TRADIER_TOKEN": ""}

# 1. Alpaca alone: enabled, rows labelled alpaca-indicative
with mock.patch.dict(os.environ, ALP), mock.patch.object(tradier_alpaca, "markets_get", side_effect=emu):
    assert q.enabled()
    msg = q.run("alert", date(2026, 11, 13), ["SPY"], True)
    assert "logged 2" in msg and "alpaca-indicative" in msg, msg
rows = q.read_ledger()
assert len(rows) == 2 and all(r["env"] == "alpaca-indicative" for r in rows), rows
print("PASS alpaca-only rows are labelled alpaca-indicative")

# 2. Tradier set but failing: falls back to Alpaca and labels the rows
calls.clear()
with mock.patch.dict(os.environ, {**ALP, "TRADIER_TOKEN": "t"}), \
        mock.patch.object(q, "_tradier_get", side_effect=RuntimeError("HTTP 401")), \
        mock.patch.object(tradier_alpaca, "markets_get", side_effect=emu):
    msg = q.run("alert", date(2026, 11, 13), ["SPY"], True)
assert "alpaca-indicative" in msg and calls, msg
print("PASS Tradier failure falls back to Alpaca")

# 3. Tradier working: Alpaca untouched, rows labelled production
calls.clear()
with mock.patch.dict(os.environ, {**ALP, "TRADIER_TOKEN": "t"}), \
        mock.patch.object(q, "_tradier_get", side_effect=lambda p, pr: emu(p, pr)), \
        mock.patch.object(tradier_alpaca, "markets_get", side_effect=AssertionError("must not be called")):
    msg = q.run("alert", date(2026, 11, 13), ["SPY"], True)
assert "(production)" in msg, msg
print("PASS working Tradier keeps the production label")

# 4. Neither source: skipped
with mock.patch.dict(os.environ, {"ALPACA_API_KEY_ID": "", "ALPACA_API_SECRET_KEY": "", "TRADIER_TOKEN": ""}):
    assert not q.enabled() and "skipped" in q.run("alert", date(2026, 11, 13), ["SPY"], True)
print("PASS no source -> skipped")
print("ALL PASS")
