"""Conflict explanation engine: human-readable narratives for resolutions."""

from __future__ import annotations

from memorymesh.contradiction_engine import Contradiction, Resolution
from memorymesh.provenance import ProvenanceTracker


class ConflictExplainer:
    """Generates rich, human-readable explanations for conflict resolutions."""

    def __init__(self, provenance: ProvenanceTracker | None = None) -> None:
        self.provenance = provenance

    def explain(self, contradiction: Contradiction) -> str:
        resolution = contradiction.resolution
        existing = contradiction.existing
        incoming = contradiction.incoming
        details = contradiction.details

        if resolution == Resolution.COEXIST:
            return self._explain_coexistence(contradiction)
        elif resolution == Resolution.SUPERSEDE:
            return self._explain_supersession(contradiction)
        elif resolution == Resolution.REJECT_NEW:
            return self._explain_rejection(contradiction)
        elif resolution == Resolution.MERGE:
            return self._explain_merge(contradiction)
        return contradiction.reason

    def explain_short(self, contradiction: Contradiction) -> str:
        r = contradiction.resolution
        e = contradiction.existing
        i = contradiction.incoming
        if r == Resolution.COEXIST:
            return f"Both kept: '{e.obj}' and '{i.obj}' apply in different contexts"
        elif r == Resolution.SUPERSEDE:
            return f"'{i.obj}' replaces '{e.obj}'"
        elif r == Resolution.REJECT_NEW:
            return f"'{i.obj}' rejected in favor of '{e.obj}'"
        elif r == Resolution.MERGE:
            return f"'{e.obj}' and '{i.obj}' merged"
        return contradiction.reason

    def _explain_coexistence(self, c: Contradiction) -> str:
        detail_type = c.details.get("type", "")
        e, i = c.existing, c.incoming

        if detail_type == "contextual_coexistence":
            e_ctx = c.details.get("existing_context", {})
            i_ctx = c.details.get("incoming_context", {})
            diff_keys = set(e_ctx) | set(i_ctx)
            ctx_parts = []
            for k in diff_keys:
                ev = e_ctx.get(k)
                iv = i_ctx.get(k)
                if ev != iv:
                    ctx_parts.append(f"{k}: '{ev}' vs '{iv}'")
            ctx_desc = "; ".join(ctx_parts) if ctx_parts else "different contexts"

            return (
                f"Allowed coexistence: '{e.subject}.{e.predicate}' has two valid values "
                f"('{e.obj}' and '{i.obj}') because they apply in different contexts "
                f"({ctx_desc}). Both memories remain active."
            )

        e_conf = self._effective_confidence(e)
        i_conf = self._effective_confidence(i)
        return (
            f"Unresolved conflict: '{e.obj}' (from {e.source}, confidence {e_conf:.2f}) "
            f"and '{i.obj}' (from {i.source}, confidence {i_conf:.2f}) have similar "
            f"confidence levels with no clear winner. Both are kept with contradiction edges."
        )

    def _explain_supersession(self, c: Contradiction) -> str:
        detail_type = c.details.get("type", "")
        e, i = c.existing, c.incoming

        if detail_type == "temporal_supersession":
            time_desc = ""
            if i.valid_from and e.valid_from:
                delta = i.valid_from - e.valid_from
                days = delta.days
                if days > 0:
                    time_desc = f" ({days} day{'s' if days != 1 else ''} newer)"
                else:
                    hours = delta.total_seconds() / 3600
                    if hours > 0:
                        time_desc = f" ({hours:.0f} hour{'s' if hours != 1 else ''} newer)"

            return (
                f"Temporal supersession: '{i.obj}'{time_desc} from {i.source} "
                f"(confidence {i.confidence:.2f}) supersedes the older value '{e.obj}' "
                f"from {e.source} (confidence {e.confidence:.2f}). "
                f"The old memory is marked as superseded and its validity window is closed."
            )

        if detail_type == "confidence_supersession":
            delta = c.details.get("confidence_delta", 0)
            e_eff = self._effective_confidence(e)
            i_eff = self._effective_confidence(i)
            return (
                f"Confidence supersession: '{i.obj}' from {i.source} "
                f"(effective confidence {i_eff:.2f}) significantly outweighs "
                f"'{e.obj}' from {e.source} (effective confidence {e_eff:.2f}) "
                f"with a confidence gap of {delta:.2f}. The weaker claim is superseded."
            )

        return (
            f"Supersession: '{i.obj}' replaces '{e.obj}' for "
            f"{e.subject}.{e.predicate}. {c.reason}"
        )

    def _explain_rejection(self, c: Contradiction) -> str:
        e, i = c.existing, c.incoming
        e_eff = self._effective_confidence(e)
        i_eff = self._effective_confidence(i)
        delta = c.details.get("confidence_delta", e_eff - i_eff)

        source_note = ""
        if self.provenance:
            e_rel = self.provenance.get_source_reliability(e.source)
            i_rel = self.provenance.get_source_reliability(i.source)
            if e_rel != i_rel:
                source_note = (
                    f" Source '{e.source}' has reliability {e_rel:.2f} while "
                    f"'{i.source}' has reliability {i_rel:.2f}."
                )

        return (
            f"Rejected: '{i.obj}' from {i.source} (confidence {i_eff:.2f}) "
            f"was rejected because '{e.obj}' from {e.source} "
            f"(confidence {e_eff:.2f}) is significantly more trustworthy "
            f"(gap: {delta:.2f}).{source_note} "
            f"The incoming memory is retracted."
        )

    def _explain_merge(self, c: Contradiction) -> str:
        return (
            f"Merged: '{c.existing.obj}' and '{c.incoming.obj}' were combined "
            f"for {c.existing.subject}.{c.existing.predicate}. {c.reason}"
        )

    def _effective_confidence(self, node) -> float:
        if self.provenance:
            return self.provenance.get_effective_confidence(node)
        return node.effective_confidence
