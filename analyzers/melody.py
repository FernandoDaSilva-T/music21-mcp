"""
Melody analysis: contour, ambitus, intervals, climax.
"""

from __future__ import annotations
from collections import Counter
from music21 import stream, note, interval
from utils.loader import (
    load_score, get_key_analysis, flatten_notes, measure_number,
    format_key, duration_name,
)
from models import MelodyResult, NoteEvent, IntervalStats, KeyResult


def _contour(notes: list[note.Note]) -> str:
    if len(notes) < 2:
        return "static"
    first_midi = notes[0].pitch.midi
    last_midi = notes[-1].pitch.midi
    max_midi = max(n.pitch.midi for n in notes)
    mid_idx = len(notes) // 2
    mid_midi = notes[mid_idx].pitch.midi

    delta = last_midi - first_midi
    if mid_midi > first_midi and mid_midi > last_midi:
        return "arch"
    if mid_midi < first_midi and mid_midi < last_midi:
        return "valley"
    if delta > 2:
        return "ascending"
    if delta < -2:
        return "descending"
    return "static"


def _interval_stats(notes: list[note.Note]) -> IntervalStats:
    if len(notes) < 2:
        return IntervalStats(
            stepwise=0, leaps=0, largest_leap="unison",
            most_common_interval="unison"
        )

    intervals = []
    for a, b in zip(notes, notes[1:]):
        try:
            iv = interval.Interval(a.pitch, b.pitch)
            intervals.append(iv)
        except Exception:
            continue

    if not intervals:
        return IntervalStats(stepwise=0, leaps=0, largest_leap="?", most_common_interval="?")

    semitone_sizes = [abs(iv.semitones) for iv in intervals]
    stepwise_count = sum(1 for s in semitone_sizes if s <= 2)
    leap_count = sum(1 for s in semitone_sizes if s > 2)
    total = len(semitone_sizes)

    largest = max(intervals, key=lambda iv: abs(iv.semitones))

    names = [iv.directedNiceName for iv in intervals]
    most_common = Counter(names).most_common(1)[0][0]

    return IntervalStats(
        stepwise=round(stepwise_count / total, 3),
        leaps=round(leap_count / total, 3),
        largest_leap=largest.niceName,
        most_common_interval=most_common,
    )


def analyze_melody(
    file_path: str,
    measures: tuple[int, int] | None = None,
    part_index: int = 0,
) -> MelodyResult:
    score = load_score(file_path, measures)
    key_obj = get_key_analysis(score)
    key_data = format_key(key_obj)

    # Select part
    parts = score.parts
    part = parts[part_index] if part_index < len(parts) else score

    notes: list[note.Note] = [
        n for n in part.flatten().notes
        if isinstance(n, note.Note)
    ]

    if not notes:
        raise ValueError("No notes found in the selected part/range.")

    midi_nums = [n.pitch.midi for n in notes]
    low = min(notes, key=lambda n: n.pitch.midi)
    high = max(notes, key=lambda n: n.pitch.midi)
    range_st = high.pitch.midi - low.pitch.midi

    climax_measure = measure_number(high)

    note_events = [
        NoteEvent(
            measure=measure_number(n),
            beat=float(n.beat) if hasattr(n, "beat") else 0.0,
            pitch=str(n.pitch),
            midi_number=n.pitch.midi,
            duration_quarters=float(n.duration.quarterLength),
        )
        for n in notes
    ]

    iv_stats = _interval_stats(notes)

    observations: list[str] = []
    if iv_stats.stepwise > 0.7:
        observations.append("Primarily stepwise motion — smooth, singable melody.")
    if iv_stats.leaps > 0.5:
        observations.append("Many leaps — dramatic or instrumental character.")
    if range_st > 19:
        observations.append(f"Wide range ({range_st} semitones) — demanding for voice/instrument.")
    if range_st < 8:
        observations.append(f"Narrow range ({range_st} semitones) — intimate, constrained character.")

    return MelodyResult(
        key=KeyResult(**key_data),
        total_notes=len(notes),
        range_semitones=range_st,
        lowest_pitch=str(low.pitch),
        highest_pitch=str(high.pitch),
        ambitus=f"{low.pitch} to {high.pitch} ({range_st} semitones)",
        interval_stats=iv_stats,
        contour=_contour(notes),
        climax_measure=climax_measure,
        notes=note_events,
        analysis_notes=observations,
    )
