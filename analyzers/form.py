"""
Musical form analysis: section detection, repetitions, form labelling.
"""

from __future__ import annotations
import hashlib
from music21 import stream
from utils.loader import load_score
from models import FormResult, FormSection


def _measure_fingerprint(measure: stream.Measure) -> str:
    """Create a compact hash of a measure's pitch content for similarity detection."""
    pitches = sorted(
        n.pitch.midi
        for n in measure.flatten().notes
        if hasattr(n, "pitch")
    )
    return hashlib.md5(str(pitches).encode()).hexdigest()[:8]


def _label_from_index(idx: int) -> str:
    """A, B, C … Z, A', B' … """
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    cycle = idx // 26
    letter = alphabet[idx % 26]
    return letter if cycle == 0 else letter + "'" * cycle


def analyze_form(file_path: str, measures: tuple[int, int] | None = None) -> FormResult:
    score = load_score(file_path, measures)

    part = score.parts[0] if score.parts else score
    all_measures = list(part.getElementsByClass("Measure"))
    total = len(all_measures)

    if total == 0:
        return FormResult(
            total_measures=0,
            detected_form="Unknown",
            sections=[],
            repetitions=[],
            observations=["No measures found."],
        )

    # ── Fingerprint every measure ──────────────────────────────────────────────
    fingerprints = [_measure_fingerprint(m) for m in all_measures]

    # ── Group into sections (consecutive measures with the same fingerprint
    #    pattern are collapsed; new material = new section) ──────────────────
    # Use a sliding window of 2 measures as the "theme unit"
    UNIT = 2
    section_map: dict[str, int] = {}   # fingerprint_pair → section_label_idx
    section_sequence: list[str] = []
    section_boundaries: list[tuple[int, int, str]] = []  # (start_m, end_m, label)

    i = 0
    while i < total:
        window = tuple(fingerprints[i: i + UNIT])
        key = str(window)
        if key not in section_map:
            section_map[key] = len(section_map)
        label = _label_from_index(section_map[key])

        # Extend current section while material matches
        start = i
        while i < total and tuple(fingerprints[i: i + UNIT]) == window:
            i += 1

        section_boundaries.append((start + 1, i, label))  # 1-indexed measures
        section_sequence.append(label)

    # ── Merge tiny sections (<2 measures) with previous ───────────────────────
    merged: list[tuple[int, int, str]] = []
    for start, end, label in section_boundaries:
        dur = end - start + 1
        if merged and dur < 2:
            prev_start, _, prev_label = merged[-1]
            merged[-1] = (prev_start, end, prev_label)
        else:
            merged.append((start, end, label))

    sections = [
        FormSection(
            label=label,
            start_measure=start,
            end_measure=end,
            duration_measures=end - start + 1,
            description=f"Section {label} ({end - start + 1} measures)",
        )
        for start, end, label in merged
    ]

    # ── Repetitions ──────────────────────────────────────────────────────────
    label_occurrences: dict[str, list[int]] = {}
    for s in sections:
        label_occurrences.setdefault(s.label, []).append(s.start_measure)

    repetitions = [
        f"Section {lbl} repeats at mm. {', '.join(str(m) for m in measures)}"
        for lbl, measures in label_occurrences.items()
        if len(measures) > 1
    ]

    # ── Infer high-level form ─────────────────────────────────────────────────
    unique_labels = list(dict.fromkeys(s.label for s in sections))
    form_str = "".join(unique_labels)

    if form_str in {"AB", "BA"}:
        form_name = "Binary (AB)"
    elif form_str in {"ABA", "ABA'", "A'BA"}:
        form_name = "Ternary (ABA)"
    elif form_str.startswith("A") and form_str.count("A") >= 3:
        form_name = "Rondo"
    elif len(set(unique_labels)) == 1:
        form_name = "Strophic (A)"
    elif len(set(unique_labels)) > 4:
        form_name = "Through-composed"
    else:
        form_name = f"Compound ({form_str})"

    observations: list[str] = []
    if total < 16:
        observations.append("Short piece — limited form analysis.")
    if len(repetitions) == 0:
        observations.append("No exact repetitions detected — possibly through-composed or highly varied.")

    return FormResult(
        total_measures=total,
        detected_form=form_name,
        sections=sections,
        repetitions=repetitions,
        observations=observations,
    )
