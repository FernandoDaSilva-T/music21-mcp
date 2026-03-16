"""
Counterpoint and voice-leading checker.
"""

from __future__ import annotations
from music21 import stream, note, chord, interval
from utils.loader import load_score, measure_number
from models import CounterpointResult, VoiceLeadingError

MAX_LEAP_SEMITONES = 12  # octave — leaps beyond this are flagged


def _pairs_at_offset(flat_parts: list, offset: float) -> list[tuple]:
    """Return simultaneous (note, part_name) pairs at a given offset."""
    result = []
    for part_name, flat in flat_parts:
        for el in flat.getElementsByOffset(offset):
            if isinstance(el, note.Note):
                result.append((el, part_name))
    return result


def _parallel_motion(
    part_a_prev: note.Note, part_a_curr: note.Note,
    part_b_prev: note.Note, part_b_curr: note.Note,
) -> str | None:
    """Return 'parallel_fifths', 'parallel_octaves', or None."""
    try:
        iv_prev = interval.Interval(part_b_prev.pitch, part_a_prev.pitch)
        iv_curr = interval.Interval(part_b_curr.pitch, part_a_curr.pitch)
        generic_prev = abs(iv_prev.generic.directed)
        generic_curr = abs(iv_curr.generic.directed)

        if generic_prev == generic_curr:
            if generic_curr == 5:
                return "parallel_fifths"
            if generic_curr == 8 or generic_curr == 1:
                return "parallel_octaves"
    except Exception:
        pass
    return None


def check_counterpoint(file_path: str, measures: tuple[int, int] | None = None) -> CounterpointResult:
    score = load_score(file_path, measures)
    errors: list[VoiceLeadingError] = []

    parts = score.parts
    if len(parts) < 2:
        return CounterpointResult(
            total_errors=0,
            score=100,
            errors=[],
            parallel_fifths_count=0,
            parallel_octaves_count=0,
            voice_crossings_count=0,
            large_leaps_count=0,
            recommendations=["Only one voice found — need at least 2 voices for counterpoint analysis."],
        )

    flat_parts = [(p.partName or f"Part {i+1}", p.flatten()) for i, p in enumerate(parts)]

    # ── Large leaps within each voice ─────────────────────────────────────────
    for part_name, flat in flat_parts:
        notes = [el for el in flat.notes if isinstance(el, note.Note)]
        for a, b in zip(notes, notes[1:]):
            try:
                iv = interval.Interval(a.pitch, b.pitch)
                if abs(iv.semitones) > MAX_LEAP_SEMITONES:
                    errors.append(VoiceLeadingError(
                        measure=measure_number(b),
                        beat=float(b.beat) if hasattr(b, "beat") else 0.0,
                        error_type="large_leap",
                        voices_involved=[part_name],
                        description=f"Leap of {iv.niceName} in {part_name}",
                    ))
            except Exception:
                pass

    # ── Parallel / voice-crossing between part pairs ──────────────────────────
    for i in range(len(flat_parts)):
        for j in range(i + 1, len(flat_parts)):
            name_a, flat_a = flat_parts[i]
            name_b, flat_b = flat_parts[j]

            notes_a = [el for el in flat_a.notes if isinstance(el, note.Note)]
            notes_b = [el for el in flat_b.notes if isinstance(el, note.Note)]

            # Align by offset
            offsets_a = {float(n.offset): n for n in notes_a}
            offsets_b = {float(n.offset): n for n in notes_b}
            shared_offsets = sorted(set(offsets_a) & set(offsets_b))

            prev_a = prev_b = None
            for off in shared_offsets:
                curr_a = offsets_a[off]
                curr_b = offsets_b[off]

                # Voice crossing
                if curr_a.pitch.midi < curr_b.pitch.midi:
                    errors.append(VoiceLeadingError(
                        measure=measure_number(curr_a),
                        beat=float(curr_a.beat) if hasattr(curr_a, "beat") else 0.0,
                        error_type="voice_crossing",
                        voices_involved=[name_a, name_b],
                        description=f"{name_a} ({curr_a.pitch}) crosses below {name_b} ({curr_b.pitch})",
                    ))

                # Parallel motion
                if prev_a and prev_b:
                    motion = _parallel_motion(prev_a, curr_a, prev_b, curr_b)
                    if motion:
                        errors.append(VoiceLeadingError(
                            measure=measure_number(curr_a),
                            beat=float(curr_a.beat) if hasattr(curr_a, "beat") else 0.0,
                            error_type=motion,
                            voices_involved=[name_a, name_b],
                            description=f"{motion.replace('_', ' ').title()} between {name_a} and {name_b}",
                        ))

                prev_a, prev_b = curr_a, curr_b

    # ── Counts ────────────────────────────────────────────────────────────────
    p5 = sum(1 for e in errors if e.error_type == "parallel_fifths")
    p8 = sum(1 for e in errors if e.error_type == "parallel_octaves")
    vc = sum(1 for e in errors if e.error_type == "voice_crossing")
    ll = sum(1 for e in errors if e.error_type == "large_leap")

    total = len(errors)
    score_val = max(0, 100 - total * 5)

    recommendations: list[str] = []
    if p5:
        recommendations.append(f"Fix {p5} parallel fifth(s) by introducing contrary or oblique motion.")
    if p8:
        recommendations.append(f"Fix {p8} parallel octave(s) — use contrary motion or substitute voicing.")
    if vc:
        recommendations.append(f"Resolve {vc} voice crossing(s) — voices should maintain their register.")
    if ll:
        recommendations.append(f"Consider resolving {ll} large leap(s) with step-wise motion in the opposite direction.")
    if not recommendations:
        recommendations.append("No significant counterpoint errors found.")

    return CounterpointResult(
        total_errors=total,
        score=score_val,
        errors=errors,
        parallel_fifths_count=p5,
        parallel_octaves_count=p8,
        voice_crossings_count=vc,
        large_leaps_count=ll,
        recommendations=recommendations,
    )
