"""Cut a score into measure ranges of similar length.

``ranges`` returns inclusive ``(start, end)`` measure numbers. Pass those
numbers to :func:`kernpy.dump` or :func:`kernpy.dumps`. The function does not
write files.

A measure lasts as long as the meter in force on the ``**kern`` spines, not as
long as the notes written in it. A pickup under ``*M4/4`` still counts as a
whole 4/4 bar. Quarter-note tempo comes from ``*MM`` unless ``tempo`` replaces
every mark. ``seconds = whole_notes * 4 * 60 / tempo``.

``duration`` is that many seconds, or a zero-argument callable sampled once per
fragment. The distribution and the seed belong to the caller. kernpy does not
import :mod:`random`, NumPy, or matplotlib, and it does not keep a seed. ``count`` splits
one score into that many fragments. With a ``**kern`` spine the split follows
audio time. Without one, ``count`` only groups barlines and does not need a
meter. ``offset`` skips a prefix of whole measures whose start times fall
before that many seconds, and therefore needs a ``**kern`` spine.

Examples:
    Fixed duration, using the ``*MM`` in the score:

    >>> import kernpy as kp
    >>> chorale, _ = kp.load('test/resources/legacy/chor009.krn')
    >>> kp.ranges(chorale, duration=8)[0]
    (1, 2)

    The same duration on a 3/4 score yields a different bar count. NumPy is
    optional and stays outside kernpy:

    >>> divertimento, _ = kp.load('test/resources/mozart/divertimento-quartet.krn')
    >>> kp.ranges(divertimento, duration=8)[0]
    (1, 4)

    A score with no metronome mark needs an explicit tempo. This fantasia also
    changes meter, so later fragments are not all two bars long:

    >>> fantasia, _ = kp.load('test/resources/grandstaff/5901766.krn')
    >>> kp.ranges(fantasia, duration=8, tempo=60)[0]
    (1, 2)
"""

from __future__ import annotations

import numbers
import re
from fractions import Fraction
from typing import Callable, List, NamedTuple, Optional, Sequence, Union

from kernpy.core.document import Document
from kernpy.core.tokens import HeaderToken


NumberSource = Union[numbers.Real, Callable[[], numbers.Real]]

_STANDARD_METER = re.compile(r"^\*M(\d+)/(\d+)$")
_ADDITIVE_METER = re.compile(r"^\*M(\d+(?:\+\d+)+)/(\d+)$")
_MIXED_METER = re.compile(r"^\*M(\d+/\d+(?:\+\d+/\d+)+)$")
_TEMPO_MARK = re.compile(r"^\*MM(\d+(?:\.\d+)?)$")
_METER_SYMBOLS = {
    "*met(C)": Fraction(1),
    "*met(c)": Fraction(1),
    "*M(C)": Fraction(1),
    "*M(c)": Fraction(1),
    "*met(C|)": Fraction(1),
    "*met(c|)": Fraction(1),
    "*M(C|)": Fraction(1),
    "*M(c|)": Fraction(1),
}


class MeasureClock(NamedTuple):
    """Whole-note length of one measure and the quarter BPM in force, if any."""

    whole_notes: Fraction
    tempo: Optional[Fraction]


def parse_meter_duration(encoding: str) -> Fraction:
    """Return the length of one bar as a fraction of a whole note.

    Args:
        encoding: A meter token such as ``*M3/4``, ``*M2+3/8``, or ``*met(C)``.

    Returns:
        Fraction: The bar length. ``*M4/4`` and common time are ``1``.

    Raises:
        ValueError: The encoding is not a supported meter. The message contains
            ``meter``.
    """
    if not isinstance(encoding, str) or encoding == "":
        raise ValueError(f"Unrecognized meter {encoding!r}.")
    if encoding in _METER_SYMBOLS:
        return _METER_SYMBOLS[encoding]

    standard = _STANDARD_METER.match(encoding)
    if standard:
        beats = int(standard.group(1))
        unit = int(standard.group(2))
        if beats <= 0 or unit <= 0:
            raise ValueError(f"Unrecognized meter {encoding!r}.")
        return Fraction(beats, unit)

    additive = _ADDITIVE_METER.match(encoding)
    if additive:
        beats = sum(int(part) for part in additive.group(1).split("+"))
        unit = int(additive.group(2))
        if beats <= 0 or unit <= 0:
            raise ValueError(f"Unrecognized meter {encoding!r}.")
        return Fraction(beats, unit)

    mixed = _MIXED_METER.match(encoding)
    if mixed:
        total = Fraction(0)
        for part in mixed.group(1).split("+"):
            beats, unit = part.split("/")
            if int(beats) <= 0 or int(unit) <= 0:
                raise ValueError(f"Unrecognized meter {encoding!r}.")
            total += Fraction(int(beats), int(unit))
        return total

    raise ValueError(f"Unrecognized meter {encoding!r}.")


def parse_tempo_mark(encoding: str) -> Fraction:
    """Return the quarter-note BPM stored in a ``*MM`` token.

    Args:
        encoding: A metronome token such as ``*MM60`` or ``*MM60.5``.

    Returns:
        Fraction: The marked quarter BPM.

    Raises:
        ValueError: The token is not a single finite BPM. A range such as
            ``*MM60-120`` is rejected. The message contains ``tempo``.
    """
    if not isinstance(encoding, str):
        raise ValueError(f"Unrecognized tempo {encoding!r}.")
    matched = _TEMPO_MARK.match(encoding)
    if matched is None:
        raise ValueError(f"Unrecognized tempo {encoding!r}.")
    tempo = Fraction(matched.group(1))
    if tempo <= 0:
        raise ValueError(f"Unrecognized tempo {encoding!r}.")
    return tempo


def skip_prefix(seconds: Sequence[Fraction], offset: Fraction) -> int:
    """Return how many leading measures start before ``offset``.

    A measure is kept when its start time is greater than or equal to
    ``offset``. The measure that contains the offset point is dropped, because
    a cut stays on a barline.

    Args:
        seconds: One duration per measure, in order.
        offset: Seconds to skip from the start of the score. ``0`` drops nothing.

    Returns:
        int: The number of measures to drop. This equals ``len(seconds)`` when
        the offset is at or past the end of the score.
    """
    elapsed = Fraction(0)
    for index, span in enumerate(seconds):
        if elapsed >= offset:
            return index
        elapsed += span
    return len(seconds)


def pack_duration(seconds: Sequence[Fraction], next_target: Callable[[], Fraction], keep_tail: bool) -> List[tuple]:
    """Pack measures into fragments that each reach a sampled duration.

    ``next_target`` is called once each time a fragment starts and measures
    remain. A measure longer than the target is its own fragment. The final
    fragment is omitted when it never reaches its target and ``keep_tail`` is
    false.

    Args:
        seconds: One duration per measure.
        next_target: Zero-argument callable returning the next target duration
            in the same unit as ``seconds``.
        keep_tail: Keep a final fragment that is shorter than its target.

    Returns:
        List[tuple]: Inclusive 1-based ``(start, end)`` indexes into ``seconds``.
    """
    pairs = []
    index = 0
    count = len(seconds)
    while index < count:
        target = next_target()
        accumulated = Fraction(0)
        end = index
        while end < count:
            accumulated += seconds[end]
            end += 1
            if accumulated >= target:
                break
        if accumulated < target and not keep_tail:
            break
        pairs.append((index + 1, end))
        index = end
    return pairs


def pack_count(seconds: Sequence[Fraction], count: int) -> List[tuple]:
    """Split measures into ``count`` fragments of as equal a duration as barlines allow.

    For cut ``i`` the target is ``i / count`` of the total. The chosen barline
    is the closest measure end that still leaves room for the remaining
    fragments. A tie uses the earlier barline.

    Args:
        seconds: One duration per measure.
        count: Number of fragments, from 1 through ``len(seconds)``.

    Returns:
        List[tuple]: Inclusive 1-based pairs covering every measure.

    Raises:
        ValueError: ``count`` is outside ``1 .. len(seconds)``. The message
            contains ``count``.
    """
    measure_count = len(seconds)
    if isinstance(count, bool) or not isinstance(count, int) or count < 1 or count > measure_count:
        raise ValueError(
            f"count must be a positive integer no greater than the number of measures ({measure_count})."
        )
    if count == 1:
        return [(1, measure_count)]

    total = sum(seconds, Fraction(0))
    cuts = []
    previous = 0
    for cut_number in range(1, count):
        target = Fraction(cut_number) * total / count
        last_allowed = measure_count - (count - cut_number)
        best_end = None
        best_distance = None
        for measure_end in range(previous + 1, last_allowed + 1):
            distance = abs(sum(seconds[:measure_end], Fraction(0)) - target)
            if best_end is None or distance < best_distance:
                best_end = measure_end
                best_distance = distance
        cuts.append(best_end)
        previous = best_end

    bounds = [0, *cuts, measure_count]
    return [(bounds[index] + 1, bounds[index + 1]) for index in range(count)]


def pack_count_by_measures(measure_count: int, count: int) -> List[tuple]:
    """Split ``measure_count`` barlines into ``count`` contiguous groups.

    Used when the score has no ``**kern`` spine, so there is no meter to turn
    into seconds. Extra measures go to the earlier groups.

    Args:
        measure_count: How many measures the document contains.
        count: Number of groups.

    Returns:
        List[tuple]: Inclusive 1-based measure pairs.

    Raises:
        ValueError: ``count`` is outside ``1 .. measure_count``. The message
            contains ``count``.
    """
    if isinstance(count, bool) or not isinstance(count, int) or count < 1 or count > measure_count:
        raise ValueError(
            f"count must be a positive integer no greater than the number of measures ({measure_count})."
        )
    base, extra = divmod(measure_count, count)
    pairs = []
    start = 1
    for index in range(count):
        size = base + (1 if index < extra else 0)
        end = start + size - 1
        pairs.append((start, end))
        start = end + 1
    return pairs


def read_measure_timeline(document: Document, fallback_meter: str, *, read_tempo: bool) -> List[MeasureClock]:
    """Read each measure's meter and, when requested, the ``*MM`` in force.

    Numeric ``*M`` wins over ``*met(C)`` and ``*met(C|)``. Spines that carry no
    meter do not vote. Explicit meters that disagree raise. The same rule
    applies to ``*MM`` values written on the same row. A mark stays in force
    until the next one. ``tempo`` on :func:`ranges` skips this metronome scan.

    Args:
        document: A loaded score that has at least one ``**kern`` spine.
        fallback_meter: Meter used when a measure has none. Same encoding as
            ``parse_meter_duration``.
        read_tempo: Read ``*MM`` tokens. When false, every clock tempo is ``None``.

    Returns:
        List[MeasureClock]: One clock per measure, in score order.

    Raises:
        ValueError: The fallback or a written meter is unsupported, or two
            ``**kern`` spines disagree. A measure that opens on a linebreak
            keeps the meter already in force. Messages contain ``meter`` or
            ``tempo``.
    """
    fallback_duration = parse_meter_duration(fallback_meter)
    tempo_by_stage = _tempo_by_stage(document) if read_tempo else None
    starts = document.measure_start_tree_stages
    clocks = []
    for measure_index, stage in enumerate(starts, start=1):
        limit = starts[measure_index] if measure_index < len(starts) else len(document.tree.stages)
        kern_nodes = _first_kern_nodes(document, stage, limit)
        if kern_nodes:
            whole_notes = _meter_duration(kern_nodes, fallback_duration, measure_index)
        elif clocks:
            # A bar can open on a linebreak row. The meter is the one already in force.
            whole_notes = clocks[-1].whole_notes
        else:
            whole_notes = fallback_duration
        clocks.append(MeasureClock(
            whole_notes=whole_notes,
            tempo=None if tempo_by_stage is None else tempo_by_stage[min(stage, len(tempo_by_stage) - 1)],
        ))
    return clocks


def ranges(
    document: Document,
    *,
    duration: Optional[NumberSource] = None,
    count: Optional[int] = None,
    tempo: Optional[numbers.Real] = None,
    offset: Optional[NumberSource] = None,
    fallback_meter: str = "*M4/4",
    keep_tail: bool = True,
) -> List[tuple]:
    """Return inclusive measure ranges that cut ``document`` into similar lengths.

    Exactly one of ``duration`` and ``count`` is required. ``duration`` is a
    number of seconds or a zero-argument callable sampled once per fragment.
    ``count`` is how many fragments this score becomes. ``offset`` is seconds
    skipped at the front, or a callable sampled once per score. ``tempo``
    replaces every ``*MM`` with one quarter-note BPM.

    A ``**kern`` spine is required for ``duration`` and for ``offset``. ``count``
    without ``offset`` also accepts a score that only has barlines.

    Args:
        document: Parsed Humdrum document.
        duration: Target seconds, or a callable returning the next target.
        count: Number of fragments.
        tempo: Quarter BPM that replaces ``*MM``. ``None`` reads the score.
        offset: Seconds to skip before the first fragment, or a callable
            sampled once. ``None`` starts at measure 1.
        fallback_meter: Meter assumed when a measure has no ``*M`` and no
            recognized ``*met(C)`` or ``*met(C|)``. Default ``*M4/4``.
        keep_tail: Keep a final duration fragment shorter than its target.
            Ignored by ``count``, which always assigns every remaining measure.

    Returns:
        List[tuple]: ``(start_measure, end_measure)`` pairs, 1-based and inclusive.
        Empty when ``offset`` moves past the end of the score, or when
        ``keep_tail`` is false and the score never reaches the duration.

    Raises:
        TypeError: ``document`` is not a :class:`Document`.
        ValueError: The budget, tempo, offset, meter, or spine combination is
            unusable. The message names ``duration``, ``count``, ``tempo``,
            ``offset``, ``meter``, ``kern``, or ``measure``.

    Examples:
        >>> import kernpy as kp
        >>> document, _ = kp.load('test/resources/fragments/scores/four_four_4.krn')
        >>> ranges(document, duration=8)
        [(1, 2), (3, 4)]
        >>> ranges(document, count=4)
        [(1, 1), (2, 2), (3, 3), (4, 4)]
    """
    if not isinstance(document, Document):
        raise TypeError(f"Expected a Document, got {type(document).__name__}.")
    if (duration is None) == (count is None):
        raise ValueError("Pass exactly one of duration or count.")
    if count is not None:
        _validate_count(count)
    if duration is not None and not callable(duration):
        duration = _as_fraction(duration, "duration", lower=0, inclusive=False)
    if tempo is not None:
        tempo = _as_fraction(tempo, "tempo", lower=0, inclusive=False)
    if offset is not None and not callable(offset):
        offset = _as_fraction(offset, "offset", lower=0, inclusive=True)

    needs_kern = duration is not None or offset is not None
    if needs_kern and not _has_kern_spine(document):
        raise ValueError("No **kern spine is available to read measure lengths.")
    measure_count = len(document.measure_start_tree_stages)
    if measure_count == 0:
        raise ValueError("No measures found.")
    if not _has_kern_spine(document):
        return pack_count_by_measures(measure_count, count)

    timeline = read_measure_timeline(document, fallback_meter, read_tempo=tempo is None)
    weights = _weights(timeline, tempo, require_tempo=duration is not None)
    dropped = 0 if offset is None else skip_prefix(weights, _as_fraction(
        offset() if callable(offset) else offset,
        "offset",
        lower=0,
        inclusive=True,
    ))
    suffix = weights[dropped:]
    if not suffix:
        return []
    if duration is not None:
        pairs = pack_duration(suffix, lambda: _as_fraction(
            duration() if callable(duration) else duration,
            "duration",
            lower=0,
            inclusive=False,
        ), keep_tail)
    else:
        pairs = pack_count(suffix, count)
    return [(start + dropped, end + dropped) for start, end in pairs]


def _validate_count(count: int) -> None:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("count must be a positive integer.")


def _as_fraction(value, name: str, *, lower: int, inclusive: bool) -> Fraction:
    bound = "non-negative" if inclusive else "positive"
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValueError(f"{name} must be a {bound} finite number.")
    try:
        number = Fraction(value) if isinstance(value, int) else Fraction(str(value))
    except (ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be a {bound} finite number.") from error
    if inclusive and number < lower or not inclusive and number <= lower:
        raise ValueError(f"{name} must be a {bound} finite number.")
    return number


def _has_kern_spine(document: Document) -> bool:
    try:
        headers = document.get_header_stage()
    except Exception:
        return False
    return any(
        isinstance(node.token, HeaderToken) and node.token.encoding == "**kern"
        for node in headers
    )


def _first_kern_nodes(document: Document, stage: int, limit: int):
    """Kern nodes on the first row of this measure that actually has a kern spine.

    The opening row is sometimes only ``!!linebreak``. The notes, and the meter
    they inherit, are on a later row of the same measure.
    """
    for probe in range(stage, limit):
        kern_nodes = [node for node in document.tree.stages[probe] if _is_kern_node(node)]
        if kern_nodes:
            return kern_nodes
    return []


def _is_kern_node(node) -> bool:
    token = node.token if isinstance(node.token, HeaderToken) else None
    if token is None and node.header_node is not None:
        token = node.header_node.token
    return isinstance(token, HeaderToken) and token.encoding == "**kern"


def _meter_duration(kern_nodes, fallback_duration: Fraction, measure_index: int) -> Fraction:
    explicit = []
    for node in kern_nodes:
        encoding = _explicit_meter(node)
        if encoding is not None:
            explicit.append(parse_meter_duration(encoding))
    if not explicit:
        return fallback_duration
    if len(set(explicit)) > 1:
        raise ValueError(f"kern spines disagree on the meter at measure {measure_index}.")
    return explicit[0]


def _explicit_meter(node) -> Optional[str]:
    signatures = node.last_signature_nodes.nodes if node.last_signature_nodes is not None else {}
    time_signature = signatures.get("TimeSignatureToken")
    if time_signature is not None:
        return time_signature.token.encoding
    meter_symbol = signatures.get("MeterSymbolToken")
    if meter_symbol is not None:
        return meter_symbol.token.encoding
    return None


def _tempo_by_stage(document: Document) -> List[Optional[Fraction]]:
    current = None
    tempos = []
    for stage in document.tree.stages:
        values = []
        for node in stage:
            if not _is_kern_node(node) or node.token is None:
                continue
            encoding = getattr(node.token, "encoding", "")
            if isinstance(encoding, str) and encoding.startswith("*MM"):
                values.append(parse_tempo_mark(encoding))
        if values:
            if len(set(values)) > 1:
                raise ValueError("kern spines disagree on the tempo.")
            current = values[0]
        tempos.append(current)
    return tempos


def _weights(timeline: Sequence[MeasureClock], tempo: Optional[Fraction], *, require_tempo: bool) -> List[Fraction]:
    if tempo is not None:
        return [clock.whole_notes * 4 * 60 / tempo for clock in timeline]
    missing = [clock for clock in timeline if clock.tempo is None]
    if missing and (require_tempo or len(missing) != len(timeline)):
        raise ValueError("No tempo is in force for a measure. Pass tempo or add a *MM mark.")
    if missing:
        return [clock.whole_notes for clock in timeline]
    return [clock.whole_notes * 4 * 60 / clock.tempo for clock in timeline]
