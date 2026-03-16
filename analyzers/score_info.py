"""
Score overview: metadata, parts, time/key signatures, duration.
"""

from __future__ import annotations
from music21 import stream, note, chord
from utils.loader import load_score
from models import ScoreInfo, PartInfo


def get_score_info(file_path: str) -> ScoreInfo:
    score = load_score(file_path, measures=None)

    # ── Metadata ──────────────────────────────────────────────────────────────
    title = composer = None
    if score.metadata:
        title = score.metadata.title
        composer = score.metadata.composer

    # ── Time signatures ───────────────────────────────────────────────────────
    time_sigs = list({
        str(ts)
        for ts in score.flatten().getElementsByClass("TimeSignature")
    })

    # ── Key signatures ────────────────────────────────────────────────────────
    key_sigs = list({
        str(ks)
        for ks in score.flatten().getElementsByClass("KeySignature")
    })

    # ── Tempo ─────────────────────────────────────────────────────────────────
    tempo_markings = list({
        str(mm)
        for mm in score.flatten().getElementsByClass("MetronomeMark")
    })

    # ── Measures ──────────────────────────────────────────────────────────────
    total_measures = 0
    if score.parts:
        total_measures = len(score.parts[0].getElementsByClass("Measure"))

    # ── Duration ─────────────────────────────────────────────────────────────
    duration_secs: float | None = None
    try:
        duration_secs = round(score.seconds, 2)
    except Exception:
        pass

    # ── Parts ─────────────────────────────────────────────────────────────────
    parts_info: list[PartInfo] = []
    for part in score.parts:
        notes_in_part = [
            n for n in part.flatten().notes
            if isinstance(n, (note.Note, chord.Chord))
        ]
        pitch_elements = [n for n in notes_in_part if isinstance(n, note.Note)]

        low = min((n.pitch.nameWithOctave for n in pitch_elements), default=None,
                  key=lambda x: [n.pitch.midi for n in pitch_elements if n.pitch.nameWithOctave == x][0])
        high = max((n.pitch.nameWithOctave for n in pitch_elements), default=None,
                   key=lambda x: [n.pitch.midi for n in pitch_elements if n.pitch.nameWithOctave == x][0])

        instr = None
        try:
            instr_obj = part.getInstrument()
            instr = instr_obj.instrumentName if instr_obj else None
        except Exception:
            pass

        parts_info.append(PartInfo(
            part_id=part.id or "",
            part_name=part.partName or part.id or "Unknown",
            instrument=instr,
            total_notes=len(notes_in_part),
            range_low=low,
            range_high=high,
        ))

    # ── Detect format ─────────────────────────────────────────────────────────
    ext = file_path.lower().split(".")[-1]
    format_map = {
        "mid": "MIDI", "midi": "MIDI",
        "xml": "MusicXML", "mxl": "MusicXML (compressed)", "musicxml": "MusicXML",
        "abc": "ABC Notation",
    }
    format_detected = format_map.get(ext, "Unknown")

    return ScoreInfo(
        title=title,
        composer=composer,
        time_signatures=time_sigs,
        key_signatures=key_sigs,
        tempo_markings=tempo_markings,
        total_measures=total_measures,
        total_parts=len(score.parts),
        parts=parts_info,
        estimated_duration_seconds=duration_secs,
        format_detected=format_detected,
    )
