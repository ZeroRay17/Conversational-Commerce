"""
Unit tests for telemetry.py — counters, histograms, LLM audit log.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from telemetry import (
    metrics, LLMCallRecord, record_llm_call, record_route_decision,
    new_request_id, set_request_id, get_request_id, timed,
    recent_llm_calls, _percentiles,
)


@pytest.fixture(autouse=True)
def reset_metrics():
    """Ensure every test starts with a clean slate."""
    metrics.reset()
    yield
    metrics.reset()


class TestCounters:
    def test_incr(self):
        metrics.incr("test.counter")
        assert metrics.get_counter("test.counter") == 1

    def test_incr_by_value(self):
        metrics.incr("test.counter", value=5)
        assert metrics.get_counter("test.counter") == 5

    def test_incr_with_tags(self):
        metrics.incr("test.counter", endpoint="chat")
        metrics.incr("test.counter", endpoint="gift")
        assert metrics.get_counter("test.counter", endpoint="chat") == 1
        assert metrics.get_counter("test.counter", endpoint="gift") == 1


class TestHistograms:
    def test_observe(self):
        for v in [10, 20, 30, 40, 50]:
            metrics.observe("test.latency", v)
        stats = metrics.histogram_stats("test.latency")
        assert stats["count"] == 5
        assert stats["avg"] == 30
        assert stats["max"] == 50

    def test_percentiles(self):
        samples = list(range(1, 101))
        stats = _percentiles(samples)
        assert stats["count"] == 100
        # p50 uses int(0.5 * 100) = 50 → sorted[50] = 51 (0-indexed)
        assert stats["p50"] == 51
        # p95 uses int(0.95 * 100) = 95 → sorted[95] = 96
        assert stats["p95"] == 96
        assert stats["max"] == 100

    def test_empty_histogram(self):
        stats = metrics.histogram_stats("not_set")
        assert stats["count"] == 0


class TestRequestID:
    def test_new_request_id_unique(self):
        r1 = new_request_id()
        r2 = new_request_id()
        assert r1 != r2
        assert len(r1) == 12

    def test_set_get(self):
        set_request_id("abc123")
        assert get_request_id() == "abc123"

    def test_default_dash(self):
        # reset thread local
        import threading
        t = threading.Thread(target=lambda: None)
        t.start()
        t.join()
        # In main thread, get_request_id returns whatever was set or "-"
        # Just verify it doesn't crash
        assert get_request_id() is not None


class TestTimedContext:
    def test_measures_elapsed(self):
        import time
        with timed("test.op") as t:
            time.sleep(0.01)
        assert t["ms"] >= 10

    def test_records_to_histogram(self):
        import time
        with timed("test.op"):
            time.sleep(0.005)
        stats = metrics.histogram_stats("test.op")
        assert stats["count"] == 1


class TestLLMCallRecord:
    def test_cost_computed(self):
        rec = LLMCallRecord(
            endpoint="chat_extract",
            model="gpt-4o-mini",
            duration_ms=500,
            input_tokens=1000,
            output_tokens=200,
        )
        assert rec.cost_usd > 0
        assert rec.cost_usd < 0.01  # should be very cheap

    def test_zero_cost_on_cache_hit(self):
        rec = LLMCallRecord(
            endpoint="chat_extract",
            model="gpt-4o-mini",
            duration_ms=0,
            cached=True,
        )
        assert rec.cost_usd == 0


class TestRecordLLMCall:
    def test_counter_incremented(self):
        rec = LLMCallRecord(
            endpoint="chat_extract",
            model="gpt-4o-mini",
            duration_ms=100,
        )
        record_llm_call(rec)
        assert metrics.get_counter("llm.calls", endpoint="chat_extract") >= 1

    def test_failure_recorded(self):
        rec = LLMCallRecord(
            endpoint="chat_extract",
            model="gpt-4o-mini",
            duration_ms=50,
            error="timeout",
        )
        record_llm_call(rec)
        assert metrics.get_counter("llm.failures", endpoint="chat_extract") >= 1

    def test_appears_in_recent(self):
        rec = LLMCallRecord(
            endpoint="chat_extract",
            model="gpt-4o-mini",
            duration_ms=100,
        )
        record_llm_call(rec)
        recent = recent_llm_calls(10)
        assert len(recent) >= 1
        assert recent[-1]["endpoint"] == "chat_extract"


class TestRecordRouteDecision:
    def test_local_only_counted(self):
        record_route_decision(
            "local_only", endpoint="chat", confidence=0.7, used_llm=False,
        )
        assert metrics.get_counter("request.total", endpoint="chat") == 1
        assert metrics.get_counter("route.local_only", endpoint="chat") == 1
        assert metrics.get_counter("route.used_llm", endpoint="chat") == 0

    def test_llm_fallback_counted(self):
        record_route_decision(
            "llm_fallback", endpoint="chat", confidence=0.1, used_llm=True,
        )
        assert metrics.get_counter("route.used_llm", endpoint="chat") == 1
        assert metrics.get_counter("route.local_only", endpoint="chat") == 0


class TestSnapshot:
    def test_returns_derived_metrics(self):
        record_route_decision("local_only", endpoint="chat", confidence=0.8, used_llm=False)
        record_route_decision("local_only", endpoint="chat", confidence=0.9, used_llm=False)
        record_route_decision("llm_fallback", endpoint="chat", confidence=0.1, used_llm=True)

        snap = metrics.snapshot()
        assert "derived" in snap
        assert snap["derived"]["total_requests"] == 3
        assert snap["derived"]["local_only"] == 2
        # 2/3 resolved locally
        assert snap["derived"]["local_resolution_rate"] == round(2 / 3, 3)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
