"""
Rhythm analysis: time signature, tempo, density, syncopation, patterns.
"""

from __future__ import annotations
from collections import Counter
from music21 import stream, note, chord, tempo
from utils.loader import load_score, get_tempo, get_time_signature, duration_name
from models import RhythmResult


def _syncopation_score(flat_stream) -> float:
    """
    Simple syncopation heuristic: ratio of off-beat note onsets.
    Beats 1 and 3 in 4/4 are 'strong'; others are 'weak'.
    """
    total = 0
    off_beat = 0
    for element in flat_stream.notes:
        try:
            beat = float(element.beat)
            total += 1
            # strong beats: 1.0 and 3.0 in 4/4
            if beat not in {1.0, 2.0, 3.0, 4.0}:
                off_beat += 1
        except Exception:
            pass
    if total == 0:
        return 0.0
    return round(off_beat / total, 3)


def _rhythm_patterns(flat_stream, top_n: int = 5) -> list[str]:
    """Return the most common rhythmic cells (duration sequences of length 3)."""
    durations = []
    for el in flat_stream.notes:
        durations.append(round(float(el.duration.quarterLength), 2))

    cells = []
    for i in range(len(durations) - 2):
        cell = tuple(durations[i:i+3])
        cells.append(cell)

    common = Counter(cells).most_common(top_n)
    result = []
    for cell, count in common:
        labels = [duration_name_from_ql(q) for q in cell]
        result.append(f"{' + '.join(labels)} (×{count})")
    return result


def duration_name_from_ql(ql: float) -> str:
    mapping = {
        4.0: "whole", 3.0: "dotted-half", 2.0: "half",
        1.5: "dotted-quarter", 1.0: "quarter", 0.75: "dotted-eighth",
        0.5: "eighth", 0.25: "16th", 0.125: "32nd",
    }
    return mapping.get(ql, f"{ql}ql")


def analyze_rhythm(file_path: str, measures: tuple[int, int] | None = None) -> RhythmResult:
    score = load_score(file_path, measures)
    flat = score.flatten()

    time_sig = get_time_signature(score)
    bpm = get_tempo(score)

    # Tempo marking text
    tempo_text: str | None = None
    for mm in flat.getElementsByClass("MetronomeMark"):
        tempo_text = str(mm)
        break

    # Total measures
    total_measures = 0
    if score.parts:
        total_measures = len(score.parts[0].getElementsByClass("Measure"))

    # Note count
    note_elements = [e for e in flat.notes]
    note_count = len(note_elements)
    density = round(note_count / total_measures, 2) if total_measures else 0.0

    # Duration in seconds
    duration_secs: float | None = None
    try:
        duration_secs = round(score.seconds, 2)
    except Exception:
        pass

    # Most common duration
    dur_counts = Counter(
        round(float(e.duration.quarterLength), 2) for e in note_elements
    )
    dominant_ql = dur_counts.most_common(1)[0][0] if dur_counts else 1.0
    dominant_dur = duration_name_from_ql(dominant_ql)

    patterns = _rhythm_patterns(flat)
    sync_score = _syncopation_score(flat)

    observations: list[str] = []
    if sync_score > 0.4:
        observations.append("High syncopation — funky, jazz, or Latin character.")
    if density > 8:
        observations.append(f"High note density ({density} notes/measure) — fast or ornate writing.")
    if density < 2:
        observations.append(f"Sparse texture ({density} notes/measure) — slow or lyrical.")
    if bpm and bpm > 160:
        observations.append(f"Fast tempo ({bpm} BPM).")
    if bpm and bpm < 60:
        observations.append(f"Very slow tempo ({bpm} BPM) — adagio or grave.")

    return RhythmResult(
        time_signature=time_sig,
        tempo_marking=tempo_text,
        estimated_bpm=bpm,
        total_measures=total_measures,
        duration_seconds=duration_secs,
        note_density=density,
        rhythmic_patterns=patterns,
        syncopation_score=sync_score,
        dominant_duration=dominant_dur,
        observations=observations,
    )
