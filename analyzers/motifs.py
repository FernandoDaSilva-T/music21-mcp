"""
Motif detection: find recurring pitch/interval patterns and their transformations.
"""

from __future__ import annotations
from collections import defaultdict
from music21 import stream, note, interval
from utils.loader import load_score, flatten_notes, measure_number
from models import MotifResult, Motif, MotifOccurrence

MOTIF_LEN = 4  # default motif length in notes


def _note_sequence(notes: list[note.Note], start: int, length: int) -> list[note.Note]:
    return notes[start: start + length]


def _intervals(notes: list[note.Note]) -> list[int]:
    result = []
    for a, b in zip(notes, notes[1:]):
        try:
            result.append(interval.Interval(a.pitch, b.pitch).semitones)
        except Exception:
            result.append(0)
    return result


def _invert(ivs: list[int]) -> list[int]:
    return [-i for i in ivs]


def _retrograde(ivs: list[int]) -> list[int]:
    return list(reversed(ivs))


def _augment(ivs: list[int]) -> list[int]:
    return [i * 2 for i in ivs]


def _diminish(ivs: list[int]) -> list[int]:
    return [i // 2 for i in ivs]


def _match_type(seed_ivs: list[int], candidate_ivs: list[int]) -> str | None:
    if candidate_ivs == seed_ivs:
        return "exact"
    if _invert(candidate_ivs) == seed_ivs:
        return "inverted"
    if _retrograde(candidate_ivs) == seed_ivs:
        return "retrograde"
    if _augment(seed_ivs) == candidate_ivs:
        return "augmented"
    if _diminish(seed_ivs) == candidate_ivs:
        return "diminished"
    # Transposition: same interval pattern regardless of starting pitch
    if candidate_ivs == seed_ivs:
        return "exact"
    # Check transposition (same intervals, different starting pitch)
    if len(candidate_ivs) == len(seed_ivs) and candidate_ivs == seed_ivs:
        return "transposed"
    return None


def _find_motif_occurrences(
    seed_ivs: list[int],
    all_notes: list[note.Note],
    seed_start: int,
    motif_len: int,
) -> list[MotifOccurrence]:
    occurrences: list[MotifOccurrence] = []

    for i in range(len(all_notes) - motif_len + 1):
        candidate = _note_sequence(all_notes, i, motif_len)
        c_ivs = _intervals(candidate)

        # Exact match
        if c_ivs == seed_ivs:
            trans = 0 if i == seed_start else candidate[0].pitch.midi - all_notes[seed_start].pitch.midi
            occurrences.append(MotifOccurrence(
                measure=measure_number(candidate[0]),
                beat=float(candidate[0].beat) if hasattr(candidate[0], "beat") else 0.0,
                transformation="exact" if i == seed_start else "transposed",
                transposition_semitones=trans if trans != 0 else None,
            ))
            continue

        match = _match_type(seed_ivs, c_ivs)
        if match and match != "exact":
            occurrences.append(MotifOccurrence(
                measure=measure_number(candidate[0]),
                beat=float(candidate[0].beat) if hasattr(candidate[0], "beat") else 0.0,
                transformation=match,
                transposition_semitones=None,
            ))

    return occurrences


def analyze_motifs(
    file_path: str,
    measures: tuple[int, int] | None = None,
    motif_length: int = MOTIF_LEN,
    min_occurrences: int = 2,
) -> MotifResult:
    score = load_score(file_path, measures)
    part = score.parts[0] if score.parts else score
    notes = [n for n in part.flatten().notes if isinstance(n, note.Note)]

    if len(notes) < motif_length:
        return MotifResult(
            total_motifs_found=0,
            motifs=[],
            observations=["Not enough notes to detect motifs."],
        )

    seen_seeds: set[str] = set()
    motifs: list[Motif] = []

    for i in range(len(notes) - motif_length + 1):
        seed = _note_sequence(notes, i, motif_length)
        seed_ivs = _intervals(seed)
        seed_key = str(seed_ivs)

        if seed_key in seen_seeds:
            continue
        seen_seeds.add(seed_key)

        occurrences = _find_motif_occurrences(seed_ivs, notes, i, motif_length)
        if len(occurrences) < min_occurrences:
            continue

        motifs.append(Motif(
            motif_id=f"M{len(motifs)+1}",
            pitches=[str(n.pitch) for n in seed],
            intervals=[f"{iv:+d}" for iv in seed_ivs],
            occurrences=occurrences,
            occurrence_count=len(occurrences),
        ))

    motifs.sort(key=lambda m: -m.occurrence_count)
    motifs = motifs[:10]  # top 10

    most_recurring = motifs[0].motif_id if motifs else None

    observations: list[str] = []
    if not motifs:
        observations.append("No recurring motifs found with the current settings.")
    else:
        observations.append(
            f"Found {len(motifs)} recurring motif(s). "
            f"Most common: {most_recurring} ({motifs[0].occurrence_count} occurrences)."
        )
        if any(m.occurrence_count > 5 for m in motifs):
            observations.append("Strong motivic development detected.")

    return MotifResult(
        total_motifs_found=len(motifs),
        motifs=motifs,
        most_recurring_motif=most_recurring,
        observations=observations,
    )
