#!/usr/bin/env python3
"""Regression tests for checker.py (no network: RPC is mocked)."""

import unittest

from checker import curated_check
from rpc_client import RpcError

CFG = {
    "tokens": [("USDC", "0x" + "11" * 20)],
    "spenders": {"Example Router": "0x" + "22" * 20},
}
OWNER = "0x" + "33" * 20


class StubRpc:
    def __init__(self, result=None, exc=None):
        self.result = result
        self.exc = exc

    def eth_call(self, to, data):
        if self.exc is not None:
            raise self.exc
        return self.result


class CuratedCheckUnreadableTest(unittest.TestCase):
    """A curated allowance() answer that is not a uint256 must count
    as unreadable, never as a zero allowance (2026-12-23 fix: null
    and "0x" answers were exempted and read as a false all-clear)."""

    def run_check(self, rpc):
        pairs = {}
        found, failed = curated_check(rpc, OWNER, CFG, pairs, 1)
        return found, failed, pairs

    def test_null_result_is_unreadable(self):
        self.assertEqual(self.run_check(StubRpc(None)), (0, 1, {}))

    def test_empty_result_is_unreadable(self):
        self.assertEqual(self.run_check(StubRpc("0x")), (0, 1, {}))

    def test_oversized_result_is_unreadable(self):
        self.assertEqual(
            self.run_check(StubRpc("0x" + "ff" * 64)), (0, 1, {}))

    def test_rpc_error_is_unreadable(self):
        self.assertEqual(
            self.run_check(StubRpc(exc=RpcError("down"))), (0, 1, {}))

    def test_real_zero_is_not_unreadable(self):
        zero = "0x" + "00" * 32
        self.assertEqual(self.run_check(StubRpc(zero)), (0, 0, {}))

    def test_nonzero_allowance_is_found(self):
        found, failed, pairs = self.run_check(
            StubRpc("0x" + "00" * 31 + "01"))
        self.assertEqual((found, failed), (1, 0))
        self.assertEqual(len(pairs), 1)


if __name__ == "__main__":
    unittest.main()
