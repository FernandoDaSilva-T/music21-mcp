"""
Pydantic models for music21 MCP server — input/output schemas.
"""

from __future__ import annotations
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional
from enum import Enum


# ─── Enums ────────────────────────────────────────────────────────────────────

class ResponseFormat(str, Enum):
    JSON = "json"
    MARKDOWN = "markdown"


class FileFormat(str, Enum):
    MIDI = "midi"
    MUSICXML = "musicxml"
    ABC = "abc"
    AUTO = "auto"


# ─── Base ─────────────────────────────────────────────────────────────────────

class BaseInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )


# ─── File / Load ──────────────────────────────────────────────────────────────

class FileInput(BaseInput):
    """Input for tools that receive a file path."""
    file_path: str = Field(
        ...,
        description="Absolute path to a MIDI (.mid), MusicXML (.xml/.mxl) or ABC file.",
        min_length=1,
    )
    measures: Optional[tuple[int, int]] = Field(
        default=None,
        description="Optional [start, end] measure range (1-indexed, inclusive). "
                    "Example: [1, 8] to analyse only the first 8 bars.",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="'markdown' for human-readable output, 'json' for structured data.",
    )

    @field_validator("file_path")
    @classmethod
    def must_be_supported_extension(cls, v: str) -> str:
        ext = v.lower().split(".")[-1]
        if ext not in {"mid", "midi", "xml", "mxl", "musicxml", "abc"}:
            raise ValueError(
                f"Unsupported extension '.{ext}'. Use .mid, .xml, .mxl or .abc"
            )
        return v


# ─── Key Analysis ─────────────────────────────────────────────────────────────

class KeyResult(BaseModel):
    tonic: str = Field(description="Root note, e.g. 'C', 'F#'")
    mode: str = Field(description="'major' or 'minor'")
    key_signature: str = Field(description="Full name, e.g. 'C major', 'A minor'")
    confidence: float = Field(description="Krumhansl-Schmuckler correlation (0-1)")
    parallel_key: str = Field(description="Parallel key (same tonic, opposite mode)")
    relative_key: str = Field(description="Relative key (same key signature)")
    alternative_keys: list[str] = Field(description="Up to 3 alternative candidates")


# ─── Harmony Analysis ─────────────────────────────────────────────────────────

class ChordEvent(BaseModel):
    measure: int
    beat: float
    offset: float = Field(description="Offset in quarter notes from score start")
    chord_name: str = Field(description="e.g. 'C major', 'G7', 'Dm7'")
    pitches: list[str] = Field(description="Individual pitch names")
    roman_numeral: str = Field(description="e.g. 'I', 'V7', 'ii', 'bVII'")
    function: str = Field(description="tonic | subdominant | dominant | ambiguous")
    is_secondary_dominant: bool
    duration_quarters: float


class HarmonyResult(BaseModel):
    key: KeyResult
    total_measures: int
    total_chords: int
    chords: list[ChordEvent]
    progression_summary: str = Field(description="Human-readable chord progression")
    cadences: list[str] = Field(description="Detected cadences with measure numbers")
    modulations: list[str] = Field(description="Detected key changes")


# ─── Melody Analysis ──────────────────────────────────────────────────────────

class NoteEvent(BaseModel):
    measure: int
    beat: float
    pitch: str
    midi_number: int
    duration_quarters: float
    dynamic: Optional[str] = None


class IntervalStats(BaseModel):
    stepwise: float = Field(description="% of intervals that are steps (m2/M2)")
    leaps: float = Field(description="% of intervals that are leaps (>M2)")
    largest_leap: str = Field(description="Largest interval found, e.g. 'P8'")
    most_common_interval: str


class MelodyResult(BaseModel):
    key: KeyResult
    total_notes: int
    range_semitones: int
    lowest_pitch: str
    highest_pitch: str
    ambitus: str = Field(description="e.g. 'C4 to G5 (19 semitones)'")
    interval_stats: IntervalStats
    contour: str = Field(description="'ascending' | 'descending' | 'arch' | 'valley' | 'static'")
    climax_measure: int = Field(description="Measure with the highest note")
    notes: list[NoteEvent]
    analysis_notes: list[str] = Field(description="Observations about the melody")


# ─── Rhythm Analysis ──────────────────────────────────────────────────────────

class RhythmResult(BaseModel):
    time_signature: str = Field(description="e.g. '4/4', '3/4', '6/8'")
    tempo_marking: Optional[str] = None
    estimated_bpm: Optional[float] = None
    total_measures: int
    duration_seconds: Optional[float] = None
    note_density: float = Field(description="Average notes per measure")
    rhythmic_patterns: list[str] = Field(description="Most common rhythmic cells found")
    syncopation_score: float = Field(description="0 (none) to 1 (heavily syncopated)")
    dominant_duration: str = Field(description="Most common note duration, e.g. 'quarter'")
    observations: list[str]


# ─── Counterpoint / Voice Leading ─────────────────────────────────────────────

class VoiceLeadingError(BaseModel):
    measure: int
    beat: float
    error_type: str = Field(
        description="parallel_fifths | parallel_octaves | voice_crossing | "
                    "large_leap | direct_fifths | hidden_octaves"
    )
    voices_involved: list[str]
    description: str


class CounterpointResult(BaseModel):
    total_errors: int
    score: int = Field(description="Quality score 0-100 (100 = no errors)")
    errors: list[VoiceLeadingError]
    parallel_fifths_count: int
    parallel_octaves_count: int
    voice_crossings_count: int
    large_leaps_count: int
    recommendations: list[str]


# ─── Form Analysis ────────────────────────────────────────────────────────────

class FormSection(BaseModel):
    label: str = Field(description="Section label: A, B, A', etc.")
    start_measure: int
    end_measure: int
    duration_measures: int
    description: str


class FormResult(BaseModel):
    total_measures: int
    detected_form: str = Field(description="e.g. 'Binary (AB)', 'Ternary (ABA)', 'Rondo', 'Through-composed'")
    sections: list[FormSection]
    repetitions: list[str] = Field(description="Detected repeated sections with measure numbers")
    observations: list[str]


# ─── Score Info ───────────────────────────────────────────────────────────────

class PartInfo(BaseModel):
    part_id: str
    part_name: str
    instrument: Optional[str] = None
    total_notes: int
    range_low: Optional[str] = None
    range_high: Optional[str] = None


class ScoreInfo(BaseModel):
    title: Optional[str] = None
    composer: Optional[str] = None
    time_signatures: list[str]
    key_signatures: list[str]
    tempo_markings: list[str]
    total_measures: int
    total_parts: int
    parts: list[PartInfo]
    estimated_duration_seconds: Optional[float] = None
    format_detected: str


# ─── Motif Analysis ───────────────────────────────────────────────────────────

class MotifOccurrence(BaseModel):
    measure: int
    beat: float
    transformation: str = Field(
        description="'exact' | 'transposed' | 'inverted' | 'retrograde' | 'augmented' | 'diminished'"
    )
    transposition_semitones: Optional[int] = None


class Motif(BaseModel):
    motif_id: str
    pitches: list[str]
    intervals: list[str]
    occurrences: list[MotifOccurrence]
    occurrence_count: int


class MotifResult(BaseModel):
    total_motifs_found: int
    motifs: list[Motif]
    most_recurring_motif: Optional[str] = None
    observations: list[str]
