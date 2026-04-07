"""
Confidence-based intent router.

Decides whether a query can be resolved with local extraction alone or
whether it needs to escalate to OpenAI. Every decision is logged with
the exact reason so downstream telemetry can audit LLM usage.

Decision matrix:
    confidence >= HIGH_THRESHOLD (0.50)    -> LOCAL_ONLY
    confidence >= MED_THRESHOLD  (0.25)    -> LOCAL_WITH_EXPANSION
    confidence <  MED_THRESHOLD            -> LLM_FALLBACK (if enabled)

This module is pure: no I/O, no global state, no OpenAI calls.
Caller decides whether to actually invoke the LLM based on the verdict.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from intent_extractor import ExtractedIntent, extract_intent

# ═══════════════════════════════════════════════════════════════════
#  Thresholds — tunable via config
# ═══════════════════════════════════════════════════════════════════

HIGH_CONFIDENCE_THRESHOLD = 0.50
MED_CONFIDENCE_THRESHOLD = 0.25


class RouteDecision(str, Enum):
    """Explicit routing verdict."""
    LOCAL_ONLY = "local_only"                # confidence high, no LLM
    LOCAL_WITH_EXPANSION = "local_expand"    # medium confidence, try expansion
    LLM_FALLBACK = "llm_fallback"            # low confidence, escalate to LLM
    LLM_DISABLED = "llm_disabled"            # LLM wanted but disabled by flag
    CACHE_HIT = "cache_hit"                  # resolved from cache, no work

    def used_llm(self) -> bool:
        return self == RouteDecision.LLM_FALLBACK


@dataclass
class RouterVerdict:
    """
    The routing decision, with full audit trail.
    Caller uses `decision` to pick the pipeline branch.
    """
    decision: RouteDecision
    intent: ExtractedIntent
    reason: str
    confidence: float
    should_call_llm: bool
    signals: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "reason": self.reason,
            "confidence": self.confidence,
            "should_call_llm": self.should_call_llm,
            "intent": {
                "age": self.intent.age,
                "sex": self.intent.sex,
                "region": self.intent.region,
                "category": self.intent.category,
                "categories": self.intent.categories[:5],
                "price_max": self.intent.price_max,
                "occasion": self.intent.occasion,
                "recipient": self.intent.recipient,
                "query": self.intent.query,
            },
            "signals": self.signals,
        }


# ═══════════════════════════════════════════════════════════════════
#  Main entry point
# ═══════════════════════════════════════════════════════════════════


def route(
    text: str,
    *,
    llm_enabled: bool = True,
    high_threshold: float = HIGH_CONFIDENCE_THRESHOLD,
    med_threshold: float = MED_CONFIDENCE_THRESHOLD,
    force_local: bool = False,
) -> RouterVerdict:
    """
    Run local extraction and decide whether LLM is needed.

    Args:
        text: user message
        llm_enabled: master switch for LLM escalation
        high_threshold: above this, skip LLM entirely
        med_threshold: between med and high, use local with expansion
        force_local: if True, never escalate to LLM regardless of confidence

    Returns:
        RouterVerdict with decision, intent, and audit trail.
    """
    intent = extract_intent(text)
    conf = intent.confidence

    # Case 1: high confidence → local only, never LLM
    if conf >= high_threshold:
        return RouterVerdict(
            decision=RouteDecision.LOCAL_ONLY,
            intent=intent,
            reason=f"confidence={conf:.2f} >= {high_threshold:.2f}",
            confidence=conf,
            should_call_llm=False,
            signals=intent.signals,
        )

    # Case 2: medium confidence → local with expansion (synonyms, fuzzy)
    if conf >= med_threshold:
        return RouterVerdict(
            decision=RouteDecision.LOCAL_WITH_EXPANSION,
            intent=intent,
            reason=f"confidence={conf:.2f} in medium band "
                   f"[{med_threshold:.2f}, {high_threshold:.2f})",
            confidence=conf,
            should_call_llm=False,
            signals=intent.signals,
        )

    # Case 3: low confidence, forced local or LLM disabled
    if force_local:
        return RouterVerdict(
            decision=RouteDecision.LOCAL_WITH_EXPANSION,
            intent=intent,
            reason=f"confidence={conf:.2f} low but force_local=True",
            confidence=conf,
            should_call_llm=False,
            signals=intent.signals + ["forced local"],
        )

    if not llm_enabled:
        return RouterVerdict(
            decision=RouteDecision.LLM_DISABLED,
            intent=intent,
            reason=f"confidence={conf:.2f} low but llm_enabled=False",
            confidence=conf,
            should_call_llm=False,
            signals=intent.signals + ["LLM disabled by flag"],
        )

    # Case 4: low confidence + LLM available → escalate
    return RouterVerdict(
        decision=RouteDecision.LLM_FALLBACK,
        intent=intent,
        reason=f"confidence={conf:.2f} < {med_threshold:.2f}",
        confidence=conf,
        should_call_llm=True,
        signals=intent.signals + ["escalating to LLM"],
    )


def merge_llm_profile(
    local_intent: ExtractedIntent,
    llm_profile: dict[str, Any],
) -> dict[str, Any]:
    """
    When LLM fallback is used, merge its output with the local intent.
    Local signals are preserved as a floor — LLM only fills gaps.

    This prevents the LLM from overriding clear local signals (e.g.,
    explicit "8 anos" should never be overridden by a hallucinated age).
    """
    merged = {
        "age": local_intent.age if local_intent.age is not None
               else llm_profile.get("age"),
        "sex": local_intent.sex or llm_profile.get("sex") or "M",
        "region": local_intent.region or llm_profile.get("region") or "SP",
        "query": local_intent.query or llm_profile.get("query") or "",
        "category": local_intent.category or llm_profile.get("category"),
        "price_max": (local_intent.price_max
                      if local_intent.price_max is not None
                      else llm_profile.get("price_max")),
        "occasion": local_intent.occasion or llm_profile.get("occasion"),
        "recipient": local_intent.recipient or llm_profile.get("recipient"),
        "_confidence": local_intent.confidence,
        "_source": "local+llm",
    }
    # Categories list from both sources (local first, then LLM additions)
    llm_cats = llm_profile.get("categories", [])
    if isinstance(llm_cats, str):
        llm_cats = [llm_cats]
    merged_cats = list(local_intent.categories)
    for c in llm_cats or []:
        if c and c not in merged_cats:
            merged_cats.append(c)
    if merged["category"] is None and merged_cats:
        merged["category"] = merged_cats[0]
    return merged
