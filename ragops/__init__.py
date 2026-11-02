"""RAGOps Lab — evaluate, debug, improve, monitor and safely release a RAG application.

FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional.
This is not real HR, legal or payroll guidance.
"""

DISCLAIMER = (
    "FICTIONAL TRAINING EXAMPLE — Nimbus Technologies and its HR policies are fictional. "
    "This is not real HR, legal or payroll guidance."
)

__version__ = "1.0.0"


def _safe_console() -> None:
    """Windows consoles often use cp1252; never let a symbol like '≈' or '→' crash a CLI."""
    import sys
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and (stream.encoding or "").lower().replace("-", "") not in ("utf8",):
                stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


_safe_console()
