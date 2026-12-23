"""Show the isolated confidence ceiling behavior; this is not an HSD replay.

Run from the repository root: python -m tools.demo_confidence_ceiling
"""

from time import perf_counter

from app.analyzer import _apply_confidence_ceilings


def main() -> None:
    cases = [
        ("AUTHOR_ATTESTED", 75, [], 75),
        ("AUTHOR_ATTESTED", 69, [], 69),
        ("AUTHOR_ATTESTED", 63, [], 63),
        ("AUTHOR_ATTESTED", 85, [], 80),
        ("AUTHORITATIVE", 85, [], 85),
        ("AUTHORITATIVE", 85, [(60, "unverified comment-thread claim")], 60),
    ]
    started = perf_counter()
    for trust, raw, independent_caps, expected in cases:
        displayed, _ = _apply_confidence_ceilings(
            raw, [{"trust": trust}], independent_caps
        )
        label = f"{trust} raw {raw}"
        if independent_caps:
            label += " + comment cap"
        print(f"{label} -> {displayed} ({'PASS' if displayed == expected else 'FAIL'})")
        if displayed != expected:
            raise AssertionError(f"{label}: expected {expected}, got {displayed}")
    print(f"{len(cases)}/{len(cases)} passed; elapsed {perf_counter() - started:.3f} s")


if __name__ == "__main__":
    main()