"""
Harmony analysis: chords, Roman numerals, cadences, modulations.
"""

from __future__ import annotations
from music21 import stream, chord, roman, key as m21key, interval
from utils.loader import (
    load_score, get_key_analysis, chord_to_roman, harmonic_function,
    measure_number, format_key,
)
from models import HarmonyResult, ChordEvent, KeyResult


def _is_secondary_dominant(rn_figure: str) -> bool:
    return "/" in rn_figure and rn_figure.upper().startswith("V")


def _detect_cadences(chords_list: list[ChordEvent], key_sig: str) -> list[str]:
    cadences = []
    for i in range(len(chords_list) - 1):
        curr = chords_list[i].roman_numeral.upper()
        nxt = chords_list[i + 1].roman_numeral.upper()
        m = chords_list[i + 1].measure

        # Authentic: V→I
        if curr in {"V", "V7"} and nxt in {"I", "I7"}:
            cadences.append(f"Authentic cadence at m.{m}")
        # Half: ?→V
        elif nxt in {"V", "V7"} and curr not in {"V", "V7"}:
            cadences.append(f"Half cadence at m.{m}")
        # Deceptive: V→vi
        elif curr in {"V", "V7"} and nxt in {"VI", "VI7"}:
            cadences.append(f"Deceptive cadence at m.{m}")
        # Plagal: IV→I
        elif curr in {"IV", "IV7"} and nxt in {"I", "I7"}:
            cadences.append(f"Plagal cadence at m.{m}")

    return cadences[:10]  # limit output


def analyze_harmony(file_path: str, measures: tuple[int, int] | None = None) -> HarmonyResult:
    score = load_score(file_path, measures)
    key_obj = get_key_analysis(score)
    key_data = format_key(key_obj)

    chord_events: list[ChordEvent] = []
    flat = score.flatten()
    total_measures = len(score.parts[0].getElementsByClass("Measure")) if score.parts else 0

    for element in flat.notes:
        if not isinstance(element, chord.Chord):
            continue

        rn_fig = chord_to_roman(element, key_obj)
        func = harmonic_function(rn_fig)

        chord_events.append(ChordEvent(
            measure=measure_number(element),
            beat=float(element.beat) if hasattr(element, "beat") else 0.0,
            offset=float(element.offset),
            chord_name=element.commonName or str(element.pitches),
            pitches=[str(p) for p in element.pitches],
            roman_numeral=rn_fig,
            function=func,
            is_secondary_dominant=_is_secondary_dominant(rn_fig),
            duration_quarters=float(element.duration.quarterLength),
        ))

    # Progression summary (deduplicated consecutive)
    seen = []
    for ce in chord_events:
        if not seen or seen[-1] != ce.roman_numeral:
            seen.append(ce.roman_numeral)
    progression_summary = " → ".join(seen[:20])

    cadences = _detect_cadences(chord_events, key_data["key_signature"])

    return HarmonyResult(
        key=KeyResult(**key_data),
        total_measures=total_measures,
        total_chords=len(chord_events),
        chords=chord_events,
        progression_summary=progression_summary,
        cadences=cadences,
        modulations=[],  # advanced modulation detection reserved for future extension
    )
