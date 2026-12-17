"""
Public API for KernPy.

The main functions for handling the input and output of **kern files are provided here.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Any, Union, Tuple, Sequence

from kernpy import Encoding
from kernpy.core import (
    Document, Importer, Exporter, ExportOptions, GraphvizExporter,
    generic,
    TokenCategoryHierarchyMapper,
    TokenCategory,
)
from kernpy.core.ranges import ranges as compute_ranges


def load(
    fp: Union[str, Path],
    *,
    raise_on_errors: Optional[bool] = False,
    raise_on_duration_mismatch: bool = False,
    meter_signature_fallback_if_not_found: Optional[str] = None,
    **kwargs,
) -> (Document, List[str]):
    """
    Load a Document object from a Humdrum **kern file-like object.

    Args:
        fp (Union[str, Path]): A path-like object representing a **kern file.
        raise_on_errors (Optional[bool], optional): If True, raise an exception if any grammar error is detected\
            during parsing.
        raise_on_duration_mismatch (bool): If True, validate per-measure rhythmic duration against the active meter
            signature and raise a ValueError on mismatch.
        meter_signature_fallback_if_not_found (Optional[str]): Fallback meter signature encoding (for example '*M4/4')
            used when no time signature token is available for a measure.

    Returns ((Document, List[str])): A tuple containing the Document object and a list of messages representing \
        grammar errors detected during parsing. If the list is empty,\
        the parsing did not detect any errors.

    Raises:
        ValueError: If the Humdrum **kern representation could not be parsed.

    Examples:
        >>> import kernpy as kp
        >>> document, errors = kp.load('BWV565.krn')
        >>> if len(errors) > 0:
        >>>     print(f"Grammar didn't recognize the following errors: {errors}")
        ['Error: Invalid **kern spine: 1', 'Error: Invalid **kern spine: 2']
        >>>     # Anyway, we can use the Document
        >>>     print(document)
        >>> else:
        >>>     print(document)
        <kernpy.core.document.Document object at 0x7f8b3b7b3d90>
    """
    return generic.Generic.read(
        path=fp,
        strict=raise_on_errors,
        error_on_duration_mismatch=raise_on_duration_mismatch,
        meter_signature_fallback_if_not_found=meter_signature_fallback_if_not_found,
    )


def loads(
    s,
    *,
    raise_on_errors: Optional[bool] = False,
    raise_on_duration_mismatch: bool = False,
    meter_signature_fallback_if_not_found: Optional[str] = None,
    **kwargs,
) -> (Document, List[str]):
    """
    Load a Document object from a string encoded in Humdrum **kern.

    Args:
        s (str): A string containing a **kern file.
        raise_on_errors (Optional[bool], optional): If True, raise an exception if any grammar error is detected\
            during parsing.
        raise_on_duration_mismatch (bool): If True, validate per-measure rhythmic duration against the active meter
            signature and raise a ValueError on mismatch.
        meter_signature_fallback_if_not_found (Optional[str]): Fallback meter signature encoding (for example '*M4/4')
            used when no time signature token is available for a measure.

    Returns ((Document, List[str])): A tuple containing the Document object and a list of messages representing \
        grammar errors detected during parsing. If the list is empty,\
        the parsing did not detect any errors.

    Raises:
        ValueError: If the Humdrum **kern representation could not be parsed.

    Examples:
        >>> import kernpy as kp
        >>> document, errors = kp.loads('**kern\n*clefG2\n=1\n4c\n4d\n4e\n4f\n')
        >>> if len(errors) > 0:
        >>>     print(f"Grammar didn't recognize the following errors: {errors}")
        ['Error: Invalid **kern spine: 1']
        >>>     # Anyway, we can use the Document
        >>>     print(document)
        >>> else:
        >>>     print(document)
        <kernpy.core.document.Document object at 0x7f8b3b7b3d90>
    """
    return generic.Generic.create(
        content=s,
        strict=raise_on_errors,
        error_on_duration_mismatch=raise_on_duration_mismatch,
        meter_signature_fallback_if_not_found=meter_signature_fallback_if_not_found,
    )


def dump(document: Document, fp: Union[str, Path], *,
         spine_types: [str] = None,
         include: [TokenCategory] = None,
         exclude: [TokenCategory] = None,
         from_measure: int = None,
         to_measure: int = None,
         encoding: Encoding = None,
         instruments: [str] = None,
         show_measure_numbers: bool = None,
         spine_ids: [int] = None
         ) -> None:
    """

    Args:
        document (Document): The Document object to write to the file.
        fp (Union[str, Path]): The file path to write the Document object.
        spine_types (Iterable): **kern, **mens, etc...
        include (Iterable): The token categories to include in the exported file. When None, all the token categories will be exported.
        exclude (Iterable): The token categories to exclude from the exported file. When None, no token categories will be excluded.
        from_measure (int): The measure to start exporting. When None, the exporter will start from the beginning of the file. The first measure is 1
        to_measure (int): The measure to end exporting. When None, the exporter will end at the end of the file.
        encoding (Encoding): The type of the **kern file to export.
        instruments (Iterable): The instruments to export. If None, all the instruments will be exported.
        show_measure_numbers (Bool): Show the measure numbers in the exported file.
        spine_ids (Iterable): The ids of the spines to export. When None, all the spines will be exported. \
            Spines ids start from 0, and they are increased by 1 for each spine to the right.


    Returns (None): None

    Raises:
        ValueError: If the document could not be exported.

    Examples:
        >>> import kernpy as kp
        >>> document, errors = kp.load('BWV565.krn')
        >>> kp.dump(document, 'BWV565_normalized.krn')
        None
        >>> # File 'BWV565_normalized.krn' will be created with the normalized **kern representation.
    """
    # Create an ExportOptions instance with only user-modified arguments
    options = generic.Generic.parse_options_to_ExportOptions(
        spine_types=spine_types,
        include=include,
        exclude=exclude,
        from_measure=from_measure,
        to_measure=to_measure,
        kern_type=encoding,
        instruments=instruments,
        show_measure_numbers=show_measure_numbers,
        spine_ids=spine_ids
    )

    return generic.Generic.store(
        document=document,
        path=fp,
        options=options
    )


def dumps(document: Document, *,
          spine_types: [str] = None,
          include: [TokenCategory] = None,
          exclude: [TokenCategory] = None,
          from_measure: int = None,
          to_measure: int = None,
          encoding: Encoding = None,
          instruments: [str] = None,
          show_measure_numbers: bool = None,
          spine_ids: [int] = None
          ) -> str:
    """

    Args:
        document (Document): The Document object to write to the file.
        fp (Union[str, Path]): The file path to write the Document object.
        spine_types (Iterable): **kern, **mens, etc...
        include (Iterable): The token categories to include in the exported file. When None, all the token categories will be exported.
        exclude (Iterable): The token categories to exclude from the exported file. When None, no token categories will be excluded.
        from_measure (int): The measure to start exporting. When None, the exporter will start from the beginning of the file. The first measure is 1
        to_measure (int): The measure to end exporting. When None, the exporter will end at the end of the file.
        encoding (Encoding): The type of the **kern file to export.
        instruments (Iterable): The instruments to export. If None, all the instruments will be exported.
        show_measure_numbers (Bool): Show the measure numbers in the exported file.
        spine_ids (Iterable): The ids of the spines to export. When None, all the spines will be exported. \
            Spines ids start from 0, and they are increased by 1 for each spine to the right.


    Returns (None): None

    Raises:
        ValueError: If the document could not be exported.

    Examples:
        >>> import kernpy as kp
        >>> document, errors = kp.load('score.krn')
        >>> kp.dumps(document)
        '**kern\n*clefG2\n=1\n4c\n4d\n4e\n4f\n*-'
    """
    # Create an ExportOptions instance with only user-modified arguments
    options = generic.Generic.parse_options_to_ExportOptions(
        spine_types=spine_types,
        include=include,
        exclude=exclude,
        from_measure=from_measure,
        to_measure=to_measure,
        kern_type=encoding,
        instruments=instruments,
        show_measure_numbers=show_measure_numbers,
        spine_ids=spine_ids
    )

    return generic.Generic.export(
        document=document,
        options=options
    )


def graph(document: Document, fp: Optional[Union[str, Path]]) -> None:
    """
    Create a graph representation of a Document object using Graphviz. Save the graph as a .dot file or indicate the\
     output file path or stream. If the output file path is None, the function will return the graphviz content as a\
        string to the standard output.

    Use the Graphviz software to convert the .dot file to an image.


    Args:
        document (Document): The Document object to export as a graphviz file.
        fp (Optional[Union[str, Path]]): The file path to write the graphviz file. If None, the function will return the\
            graphviz content as a string to the standard output.

    Returns (None): None

    Examples:
        >>> import kernpy as kp
        >>> document, errors = kp.load('score.krn')
        >>> kp.graph(document, 'score.dot')
        None
        >>> # File 'score.dot' will be created with the graphviz representation of the Document object.
        >>> kp.graph(document, None)
        'digraph G { ... }'
    """
    return generic.Generic.store_graph(
        document=document,
        path=fp
    )


def concat(
        contents: List[str],
        *,
        separator: Optional[str] = '\n',
) -> Tuple[Document, List[Tuple[int, int]]]:
    """
    Concatenate multiple **kern fragments into a single Document object. \
     All the fragments should be presented in order. Each fragment does not need to be a complete **kern file. \

    Warnings:
        Processing a large number of files in a row may take some time.
         This method performs as many `kp.read` operations as there are fragments to concatenate.
    Args:
        contents (Sequence[str]): List of **kern strings
        separator (Optional[str]): Separator string to separate the **kern fragments. Default is '\n' (newline).

    Returns (Tuple[Document, List[Tuple[int, int]]]): Document object and \
      and a List of Pairs (Tuple[int, int]) representing the measure fragment indexes of the concatenated document.

    Examples:
        >>> import kernpy as kp
        >>> contents = ['**kern\n4e\n4f\n4g\n*-\n', '4a\n4b\n4c\n*-\n=\n', '4d\n4e\n4f\n*-\n']
        >>> document, indexes = kp.concat(contents)
        >>> indexes
        [(0, 3), (3, 6), (6, 9)]
        >>> document, indexes = kp.concat(contents, separator='\n')
        >>> indexes
        [(0, 3), (3, 6), (6, 9)]
        >>> document, indexes = kp.concat(contents, separator='')
        >>> indexes
        [(0, 3), (3, 6), (6, 9)]
        >>> for start, end in indexes:
        >>>     print(kp.dumps(document, from_measure=start, to_measure=end)))
    """
    return generic.Generic.concat(
        contents=contents,
        separator=separator,
    )


def merge(
        contents: List[str],
        *,
        raise_on_errors: Optional[bool] = False,
    raise_on_header_mismatch: bool = True,
    only_check_core_spines: bool = False,
) -> Tuple[Document, List[Tuple[int, int]]]:
    """
    Merge multiple full **kern documents into one document.

    The merge process validates spine header compatibility. By default all headers are compared.
    If ``only_check_core_spines=True``, only core headers (for example **kern/**mens) are checked.

    Warnings:
        Processing a large number of files in a row may take some time.
         This method performs as many `kp.read` operations as there are fragments to concatenate.
    Args:
        contents (Sequence[str]): List of **kern strings
        raise_on_errors (Optional[bool], optional): If True, raise an exception if parsing produces grammar errors.
        raise_on_header_mismatch (bool): If True, raise ``ValueError`` when documents are structurally incompatible.
        only_check_core_spines (bool): If True, compare only core spines during compatibility checks.

    Returns (Tuple[Document, List[Tuple[int, int]]]): Document object and \
      and a List of Pairs (Tuple[int, int]) representing the measure fragment indexes of the concatenated document.

    Examples:
        >>> import kernpy as kp
        >>> contents = ['**kern\n=1\n4c\n*-\n', '**kern\n=1\n4d\n*-\n']
        >>> document, indexes = kp.merge(contents)
    """
    return generic.Generic.merge(
        contents=contents,
        strict=raise_on_errors,
        raise_on_header_mismatch=raise_on_header_mismatch,
        only_check_core_spines=only_check_core_spines,
    )


def spine_types(
        document: Document,
        headers: Optional[Sequence[str]] = None
) -> List[str]:
    """
    Get the spines of a Document object.

    Args:
        document (Document): Document object to get spines from
        headers (Optional[Sequence[str]]): List of spine types to get. If None, all spines are returned. Using a \
         header will return all the spines of that type.

    Returns (List[str]): List of spines

    Examples:
        >>> import kernpy as kp
        >>> document, _ = kp.read('path/to/file.krn')
        >>> kp.spine_types(document)
        ['**kern', '**kern', '**kern', '**kern', '**root', '**harm']
        >>> kp.spine_types(document, None)
        ['**kern', '**kern', '**kern', '**kern', '**root', '**harm']
        >>> kp.spine_types(document, headers=None)
        ['**kern', '**kern', '**kern', '**kern', '**root', '**harm']
        >>> kp.spine_types(document, headers=['**kern'])
        ['**kern', '**kern', '**kern', '**kern']
        >>> kp.spine_types(document, headers=['**kern', '**root'])
        ['**kern', '**kern', '**kern', '**kern', '**root']
        >>> kp.spine_types(document, headers=['**kern', '**root', '**harm'])
        ['**kern', '**kern', '**kern', '**kern', '**root', '**harm']
        >>> kp.spine_types(document, headers=[])
        []
    """
    return generic.Generic.get_spine_types(
        document=document,
        spine_types=headers
    )



def is_monophonic(
        document: Document,
) -> bool:
    """
    Check if a Document object is monophonic. Checks if the Document object has only one **kern spine, \
    no chord tokens, and at least one note or rest token. \

    Args:
        document (Document): Document object to check


    Returns (bool): True if the Document object is monophonic, False otherwise.

    Examples:
        >>> import kernpy as kp
        >>> document_a, _ = kp.load('path/to/monophonic-file.krn')
        >>> kp.is_monophonic(document_a)
        True
        >>> document_b, _ = kp.load('path/to/polyphonic-file.krn')
        >>> kp.is_monophonic(document_b)
        False
    """
    number_of_kern_spines = len(spine_types(document, headers=['**kern']))
    number_of_chord_tokens = len(document.get_all_tokens(filter_by_categories=[TokenCategory.CHORD]))
    there_is_any_note_rest_token = len(document.get_all_tokens(filter_by_categories=[TokenCategory.NOTE_REST])) > 0

    return (number_of_kern_spines == 1
            and number_of_chord_tokens == 0
            and there_is_any_note_rest_token)


def ranges(
    document: Document,
    *,
    duration=None,
    count: int = None,
    tempo=None,
    offset=None,
    fallback_meter: str = "*M4/4",
    keep_tail: bool = True,
) -> List[Tuple[int, int]]:
    """
    Cut a document into inclusive ``(start, end)`` measure ranges.

    Pass each pair to :func:`dump` or :func:`dumps`. This function does not write files.
    Exactly one of ``duration`` and ``count`` is required.

    ``duration`` is the target length in seconds, or a zero-argument callable sampled once
    per fragment. The distribution and the seed belong to your code. kernpy only calls the
    function and uses the number it returns. It does not import :mod:`random`, NumPy, or
    matplotlib. Create the generator outside the function so the seed advances.

    ``count`` is how many fragments this one score becomes. With a ``**kern`` spine the
    fragments share audio time, using each measure's meter. Without a ``**kern`` spine,
    ``count`` groups barlines evenly and does not need a meter. ``duration`` and ``offset``
    need a ``**kern`` spine, because both read the length of each measure.

    A measure lasts as long as the meter in force, not as long as its notes. ``*M4/4`` at
    quarter = 60 is 4 seconds. ``*M3/4`` at the same tempo is 3 seconds. ``tempo`` replaces
    every ``*MM``. When ``tempo`` is omitted, each measure uses the ``*MM`` in force.
    ``offset`` drops whole measures that start before that many seconds. It may be a number
    or a callable sampled once per score.

    Args:
        document (Document): Parsed score.
        duration: Target seconds, or a callable ``() -> number`` sampled once per fragment.
        count (int): Number of fragments for this score.
        tempo: Quarter-note BPM that replaces ``*MM``. Omit it to read the score.
        offset: Seconds to skip at the start, or a callable sampled once. Omit it to start
            at measure 1.
        fallback_meter (str): Meter used when a measure has no ``*M`` and no ``*met(C)`` or
            ``*met(C|)``. Default ``*M4/4``.
        keep_tail (bool): Keep a final duration fragment that is shorter than its target.
            ``count`` always keeps every remaining measure.

    Returns (List[Tuple[int, int]]): Inclusive 1-based measure pairs.

    Raises:
        TypeError: ``document`` is not a Document.
        ValueError: The arguments, the meter, the tempo, or the spines cannot produce a cut.
            ``duration`` or ``offset`` on a file with no ``**kern`` spine raises.

    Examples:
        Eight seconds of 4/4 at ``*MM60`` is two bars. The same call on 3/4 music takes more
        bars, because each bar is only three seconds:

        >>> import kernpy as kp
        >>> document, _ = kp.load('test/resources/fragments/scores/four_four_4.krn')
        >>> list(kp.ranges(document, duration=8))
        [(1, 2), (3, 4)]
        >>> for start, end in kp.ranges(document, count=2):
        ...     fragment = kp.dumps(document, from_measure=start, to_measure=end)
        ...     fragment.splitlines()[0]
        '**kern'
        '**kern'

        A distribution is any zero-argument callable. The seed stays in your generator:

        >>> import random
        >>> eight, _ = kp.load('test/resources/fragments/scores/four_four_8.krn')
        >>> length = random.Random(0)
        >>> kp.ranges(eight, duration=lambda: length.uniform(6, 10))
        [(1, 3), (4, 6), (7, 8)]

        NumPy uses the same hook. Install it yourself; kernpy does not depend on it:

        >>> import numpy as np
        >>> bitgen = np.random.default_rng(0)
        >>> numpy_pairs = kp.ranges(eight, duration=lambda: float(bitgen.uniform(6, 10)))
        >>> numpy_pairs[0][0]
        1

        Real files in this repository. ``chor009.krn`` is 4/4 at ``*MM60``, so eight seconds
        is the first two measures. ``divertimento-quartet.krn`` is 3/4 at ``*MM70``.
        ``5901766.krn`` changes meter and has no ``*MM``, so pass ``tempo``:

        >>> chorale, _ = kp.load('test/resources/legacy/chor009.krn')
        >>> kp.ranges(chorale, duration=8)[0]
        (1, 2)
        >>> divertimento, _ = kp.load('test/resources/mozart/divertimento-quartet.krn')
        >>> kp.ranges(divertimento, duration=8)[0]
        (1, 4)
        >>> fantasia, _ = kp.load('test/resources/grandstaff/5901766.krn')
        >>> kp.ranges(fantasia, duration=8, tempo=60)[0]
        (1, 2)
        >>> len(kp.ranges(fantasia, count=4))
        4
    """
    return compute_ranges(
        document,
        duration=duration,
        count=count,
        tempo=tempo,
        offset=offset,
        fallback_meter=fallback_meter,
        keep_tail=keep_tail,
    )

