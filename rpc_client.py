"""Minimal JSON-RPC client with endpoint rotation and retries.

No API keys. Free public RPCs rate-limit and fail intermittently, so every
call tries each configured endpoint in turn with exponential backoff.
"""

import re
import threading
import time

import requests

# Matches messages like "ranges over 100 blocks are not supported".
RANGE_LIMIT_RE = re.compile(r"ranges? over (\d+) blocks?", re.IGNORECASE)


class RpcError(Exception):
    """An RPC call failed on every configured endpoint."""

    def __init__(self, message, range_limit=None):
        super().__init__(message)
        self.range_limit = range_limit


class RpcClient:
    def __init__(self, urls, timeout=25, max_retries=3):
        self.urls = list(urls)
        self.timeout = timeout
        self.max_retries = max_retries
        self._next = 0  # round-robin start index
        # call() runs from several threads at once (the checker's worker
        # pool), so the round-robin index is guarded by a lock.
        self._lock = threading.Lock()

    def _claim_start(self):
        """Take the next round-robin start index, advancing it by one.

        Previously _next was never advanced, so every call started at
        endpoint 0 and the "rotation" never happened — the first
        endpoint took all the load and the fallbacks were only reached
        after it failed.
        """
        with self._lock:
            start = self._next
            self._next = (self._next + 1) % len(self.urls)
            return start

    def _post(self, url, payload):
        resp = requests.post(url, json=payload, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        # BUG fixed 2026-12-15: some nodes answer with an explicit
        # "error": null alongside the result. The old `"error" in
        # data` check then called None.get(...) and every call to
        # such a node failed (verified with a mocked response:
        # {"result": "0x123", "error": null} raised RpcError
        # "'NoneType' object has no attribute 'get'" instead of
        # returning the result). Only a truthy error is an error,
        # and a non-dict error value is reported as-is.
        if isinstance(data, dict) and data.get("error"):
            err = data["error"]
            msg = (err.get("message", str(err))
                   if isinstance(err, dict) else str(err))
            limit = None
            m = RANGE_LIMIT_RE.search(msg)
            if m:
                limit = int(m.group(1))
            raise RpcError(msg, range_limit=limit)
        if not isinstance(data, dict):
            raise RpcError(f"malformed JSON-RPC response: {data!r}")
        return data.get("result")

    def call(self, method, params, request_id=1):
        """Call an RPC method, rotating endpoints and retrying on failure."""
        last_exc = None
        attempts = self.max_retries * len(self.urls)
        start = self._claim_start()
        for attempt in range(attempts):
            url = self.urls[(start + attempt) % len(self.urls)]
            try:
                return self._post(
                    url,
                    {"jsonrpc": "2.0", "id": request_id,
                     "method": method, "params": params},
                )
            except RpcError as exc:
                # A range-limit error is a property of the endpoint, not a
                # transient failure: surface it immediately so the caller
                # can shrink its block range instead of retrying in vain.
                if exc.range_limit is not None:
                    raise
                last_exc = exc
            except Exception as exc:  # network error, bad JSON, HTTP 5xx
                last_exc = RpcError(str(exc))
            if attempt < attempts - 1:
                # No sleep after the final attempt: there is nothing
                # left to retry, so sleeping only delays the error
                # (verified: a dead endpoint slept 1+2+4s and then
                # raised anyway — the last 4s was pure waste).
                time.sleep(min(2 ** attempt, 8))
        raise RpcError(f"{method} failed on all endpoints: {last_exc}")

    def block_number(self):
        # BUG fixed 2026-12-09: a node can answer eth_blockNumber
        # with a null result (syncing node) — int(None, 16) then raised
        # an uncaught TypeError and main() died with a raw traceback,
        # because it only catches RpcError around this call. A missing
        # or unparseable result is now an RpcError, so the caller gets
        # the clean "could not reach any RPC endpoint" error instead.
        result = self.call("eth_blockNumber", [])
        if result is None:
            raise RpcError("eth_blockNumber returned no result")
        try:
            return int(result, 16)
        except (TypeError, ValueError):
            raise RpcError(
                f"eth_blockNumber returned unparseable result: "
                f"{result!r}")

    def eth_call(self, to, data, block="latest"):
        return self.call("eth_call", [{"to": to, "data": data}, block])

    def get_logs(self, from_block, to_block, topics):
        return self.call(
            "eth_getLogs",
            [{
                "fromBlock": hex(from_block),
                "toBlock": hex(to_block),
                "topics": topics,
            }],
        )
