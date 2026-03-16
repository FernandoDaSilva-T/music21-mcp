"""
Utilities for loading scores and converting music21 objects to plain dicts.
"""

from __future__ import annotations
import os
from typing import Optional
import music21
from music21 import converter, stream, note, chord, roman, key as m21key


def load_score(file_path: str, measures: Optional[tuple[int, int]] = None) -> stream.Score:
    """Load a MIDI/MusicXML/ABC file into a music21 Score."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    score: stream.Score = converter.parse(file_path)

    if measures:
        start, end = measures
        score = score.measures(start, end)

    return score


def get_key_analysis(score: stream.Score) -> m21key.Key:
    """Run Krumhansl-Schmuckler key-finding algorithm on the score."""
    return score.analyze("key")


def flatten_notes(score: stream.Score) -> list[note.Note]:
    """Return all Note objects from the score (excludes rests)."""
    return [n for n in score.flatten().notes if isinstance(n, note.Note)]


def flatten_chords(score: stream.Score) -> list[chord.Chord]:
    """Return all Chord objects from the score."""
    return [c for c in score.flatten().notes if isinstance(c, chord.Chord)]


def get_time_signature(score: stream.Score) -> str:
    """Return the first time signature found."""
    for ts in score.flatten().getElementsByClass("TimeSignature"):
        return str(ts)
    return "4/4"


def get_tempo(score: stream.Score) -> Optional[float]:
    """Return the first tempo marking (BPM) found."""
    for mm in score.flatten().getElementsByClass("MetronomeMark"):
        return float(mm.number)
    return None


def chord_to_roman(ch: chord.Chord, key_obj: m21key.Key) -> str:
    """Convert a chord to its Roman numeral in a given key. Returns '?' on failure."""
    try:
        rn = roman.romanNumeralFromChord(ch, key_obj)
        return rn.figure
    except Exception:
        return "?"


def harmonic_function(roman_figure: str) -> str:
    """Map a Roman numeral to its harmonic function."""
    fig = roman_figure.upper().replace("7", "").replace("9", "")
    tonic = {"I", "III", "VI"}
    subdominant = {"II", "IV"}
    dominant = {"V", "VII"}
    if fig in tonic:
        return "tonic"
    if fig in subdominant:
        return "subdominant"
    if fig in dominant:
        return "dominant"
    return "ambiguous"


def measure_number(element) -> int:
    """Return the measure number for a music21 element (1-indexed)."""
    m = element.measureNumber
    return m if m is not None else 0


def duration_name(dur: music21.duration.Duration) -> str:
    """Return a human-readable duration name."""
    mapping = {
        4.0: "whole",
        3.0: "dotted half",
        2.0: "half",
        1.5: "dotted quarter",
        1.0: "quarter",
        0.75: "dotted eighth",
        0.5: "eighth",
        0.25: "sixteenth",
        0.125: "thirty-second",
    }
    return mapping.get(round(dur.quarterLength, 3), f"{dur.quarterLength}ql")


def format_key(key_obj: m21key.Key) -> dict:
    """Convert a music21 Key to a serialisable dict."""
    tonic = key_obj.tonic.name
    mode = key_obj.mode
    confidence = getattr(key_obj, "correlationCoefficient", 0.0)

    parallel = m21key.Key(tonic, "minor" if mode == "major" else "major")
    relative = key_obj.relative

    alternatives: list[str] = []
    try:
        for alt_key in key_obj.alternateInterpretations[:3]:
            alternatives.append(f"{alt_key.tonic.name} {alt_key.mode}")
    except Exception:
        pass

    return {
        "tonic": tonic,
        "mode": mode,
        "key_signature": f"{tonic} {mode}",
        "confidence": round(float(confidence), 4),
        "parallel_key": f"{parallel.tonic.name} {parallel.mode}",
        "relative_key": f"{relative.tonic.name} {relative.mode}",
        "alternative_keys": alternatives,
    }
