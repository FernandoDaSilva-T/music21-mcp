"""
music21 MCP Server — Analysis tools for MIDI and MusicXML files.

Tools:
  score_info         — Overview of a score (metadata, parts, signatures)
  analyze_key        — Detect tonality using Krumhansl-Schmuckler algorithm
  analyze_harmony    — Chord extraction, Roman numerals, cadences
  analyze_melody     — Contour, ambitus, intervals, climax
  analyze_rhythm     — Time signature, tempo, density, syncopation
  analyze_form       — Section detection, repetitions, form name
  check_counterpoint — Voice-leading errors, parallel motion, voice crossings
  analyze_motifs     — Recurring pitch/interval patterns and transformations
"""

from __future__ import annotations
import json
import sys
import os

# Allow imports from project root
sys.path.insert(0, os.path.dirname(__file__))

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional

from models import ResponseFormat
from utils.loader import load_score, get_key_analysis, format_key
from analyzers.harmony import analyze_harmony
from analyzers.melody import analyze_melody
from analyzers.rhythm import analyze_rhythm
from analyzers.form import analyze_form
from analyzers.counterpoint import check_counterpoint
from analyzers.score_info import get_score_info
from analyzers.motifs import analyze_motifs

# ─── Server ───────────────────────────────────────────────────────────────────

mcp = FastMCP("music21_mcp")

# ─── Shared input helpers ─────────────────────────────────────────────────────

SUPPORTED_EXTENSIONS = {"mid", "midi", "xml", "mxl", "musicxml", "abc"}


def _validate_ext(path: str) -> str:
    ext = path.lower().split(".")[-1]
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension '.{ext}'. "
            f"Supported: {', '.join('.' + e for e in sorted(SUPPORTED_EXTENSIONS))}"
        )
    return path


def _fmt(data: object, fmt: ResponseFormat) -> str:
    """Serialise a Pydantic model or dict to JSON or Markdown string."""
    if fmt == ResponseFormat.JSON:
        if hasattr(data, "model_dump"):
            return json.dumps(data.model_dump(), indent=2, ensure_ascii=False)
        return json.dumps(data, indent=2, ensure_ascii=False)
    # Markdown: pretty JSON (no special renderer yet — can be extended)
    if hasattr(data, "model_dump"):
        return _to_markdown(data.model_dump())
    return _to_markdown(data)


def _to_markdown(d: dict, indent: int = 0) -> str:
    lines = []
    prefix = "  " * indent
    for k, v in d.items():
        key_label = k.replace("_", " ").title()
        if isinstance(v, dict):
            lines.append(f"{prefix}**{key_label}:**")
            lines.append(_to_markdown(v, indent + 1))
        elif isinstance(v, list):
            if not v:
                lines.append(f"{prefix}**{key_label}:** *(none)*")
            elif isinstance(v[0], dict):
                lines.append(f"{prefix}**{key_label}:**")
                for item in v:
                    lines.append(_to_markdown(item, indent + 1))
                    lines.append("")
            else:
                items = ", ".join(str(i) for i in v)
                lines.append(f"{prefix}**{key_label}:** {items}")
        else:
            lines.append(f"{prefix}**{key_label}:** {v}")
    return "\n".join(lines)


def _handle_error(e: Exception) -> str:
    if isinstance(e, FileNotFoundError):
        return f"Error: {e}. Check the file path."
    if isinstance(e, ValueError):
        return f"Error: {e}"
    return f"Error: Unexpected problem — {type(e).__name__}: {e}"


# ─── Pydantic Input Models ────────────────────────────────────────────────────

class FileInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    file_path: str = Field(
        ...,
        description="Absolute path to a MIDI (.mid/.midi), MusicXML (.xml/.mxl) or ABC (.abc) file.",
        min_length=1,
    )
    measures: Optional[tuple[int, int]] = Field(
        default=None,
        description="Optional [start, end] measure range (1-indexed, inclusive), e.g. [1, 8].",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="Output format: 'markdown' (default, human-readable) or 'json' (machine-readable).",
    )

    @field_validator("file_path")
    @classmethod
    def check_ext(cls, v: str) -> str:
        return _validate_ext(v)


class MelodyInput(FileInput):
    part_index: int = Field(
        default=0,
        description="Index of the part to analyse (0 = first/top part).",
        ge=0,
    )


class MotifInput(FileInput):
    motif_length: int = Field(
        default=4,
        description="Number of notes that constitute one motif unit (default 4).",
        ge=2, le=8,
    )
    min_occurrences: int = Field(
        default=2,
        description="Minimum times a pattern must appear to be reported (default 2).",
        ge=2,
    )


# ─── Tools ────────────────────────────────────────────────────────────────────

@mcp.tool(
    name="score_info",
    annotations={
        "title": "Score Overview",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_score_info(params: FileInput) -> str:
    """Get a full overview of a score: title, composer, parts, time/key signatures, duration.

    Args:
        params (FileInput): file_path, response_format

    Returns:
        str: ScoreInfo with title, composer, time_signatures, key_signatures,
             tempo_markings, total_measures, total_parts, parts[], estimated_duration_seconds.
    """
    try:
        result = get_score_info(params.file_path)
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="analyze_key",
    annotations={
        "title": "Key / Tonality Analysis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_analyze_key(params: FileInput) -> str:
    """Detect the key and tonality of a score using the Krumhansl-Schmuckler algorithm.

    Args:
        params (FileInput): file_path, optional measures range, response_format

    Returns:
        str: KeyResult with tonic, mode, key_signature, confidence (0-1),
             parallel_key, relative_key, alternative_keys[].
    """
    try:
        score = load_score(params.file_path, params.measures)
        key_obj = get_key_analysis(score)
        key_data = format_key(key_obj)
        if params.response_format == ResponseFormat.JSON:
            return json.dumps(key_data, indent=2)
        return _to_markdown(key_data)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="analyze_harmony",
    annotations={
        "title": "Harmony Analysis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_analyze_harmony(params: FileInput) -> str:
    """Analyse the harmonic content of a score: chords, Roman numerals, cadences, progression summary.

    Args:
        params (FileInput): file_path, optional measures range, response_format

    Returns:
        str: HarmonyResult with key, total_measures, total_chords, chords[],
             progression_summary, cadences[], modulations[].
    """
    try:
        result = analyze_harmony(params.file_path, params.measures)
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="analyze_melody",
    annotations={
        "title": "Melody Analysis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_analyze_melody(params: MelodyInput) -> str:
    """Analyse a melodic line: ambitus, contour, intervals, climax position, note list.

    Args:
        params (MelodyInput): file_path, optional measures range, part_index (default 0), response_format

    Returns:
        str: MelodyResult with key, total_notes, range_semitones, lowest/highest pitch,
             ambitus, interval_stats, contour, climax_measure, notes[], analysis_notes[].
    """
    try:
        result = analyze_melody(params.file_path, params.measures, params.part_index)
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="analyze_rhythm",
    annotations={
        "title": "Rhythm Analysis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_analyze_rhythm(params: FileInput) -> str:
    """Analyse rhythmic characteristics: time signature, tempo, note density, syncopation, patterns.

    Args:
        params (FileInput): file_path, optional measures range, response_format

    Returns:
        str: RhythmResult with time_signature, tempo_marking, estimated_bpm,
             total_measures, duration_seconds, note_density, rhythmic_patterns[],
             syncopation_score (0-1), dominant_duration, observations[].
    """
    try:
        result = analyze_rhythm(params.file_path, params.measures)
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="analyze_form",
    annotations={
        "title": "Musical Form Analysis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_analyze_form(params: FileInput) -> str:
    """Detect musical form sections (A, B, A', …), repetitions, and overall structure (Binary, Ternary, Rondo…).

    Args:
        params (FileInput): file_path, optional measures range, response_format

    Returns:
        str: FormResult with total_measures, detected_form, sections[],
             repetitions[], observations[].
    """
    try:
        result = analyze_form(params.file_path, params.measures)
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="check_counterpoint",
    annotations={
        "title": "Counterpoint & Voice Leading Check",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_check_counterpoint(params: FileInput) -> str:
    """Check voice-leading quality: parallel fifths/octaves, voice crossings, large leaps.

    Args:
        params (FileInput): file_path, optional measures range, response_format

    Returns:
        str: CounterpointResult with total_errors, score (0-100), errors[],
             parallel_fifths_count, parallel_octaves_count, voice_crossings_count,
             large_leaps_count, recommendations[].
    """
    try:
        result = check_counterpoint(params.file_path, params.measures)
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="analyze_motifs",
    annotations={
        "title": "Motif Analysis",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tool_analyze_motifs(params: MotifInput) -> str:
    """Detect recurring melodic motifs and their transformations (transposition, inversion, retrograde…).

    Args:
        params (MotifInput): file_path, optional measures range, motif_length (default 4),
                             min_occurrences (default 2), response_format

    Returns:
        str: MotifResult with total_motifs_found, motifs[] (each with pitches, intervals,
             occurrences[], transformation types), most_recurring_motif, observations[].
    """
    try:
        result = analyze_motifs(
            params.file_path,
            params.measures,
            params.motif_length,
            params.min_occurrences,
        )
        return _fmt(result, params.response_format)
    except Exception as e:
        return _handle_error(e)


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
