# Changelog

Release notes up to 1.9.3 are in [GitHub Releases](https://github.com/OMR-PRAIG-UA-ES/kernpy/releases).

## Unreleased

### Added

- `kp.ranges(document, *, duration, count, tempo, offset, fallback_meter, keep_tail)` returns inclusive `(start, end)` measure numbers so a score can be cut into fragments of similar length. A bar lasts as long as the meter in force on the `**kern` spines (`*M4/4` at quarter = 60 is 4 seconds; `*M3/4` at the same tempo is 3 seconds). Pass each pair to `kp.dump`.
- `duration` is seconds, or a function you write that returns the next target. The distribution and the seed belong to that function. kernpy calls it once per fragment and does not import `random`, NumPy, or matplotlib.
- `count` is how many fragments one score becomes. With a `**kern` spine the fragments share audio time. Without one, `count` groups barlines. `duration` and `offset` need a `**kern` spine.
- `tempo` replaces every `*MM`. Leave it out to use the mark in the score. A file with no `*MM` needs `tempo` when `duration` is set.
- `offset` drops whole bars that start before that many seconds. A function passed as `offset` is sampled once per score.
- `keep_tail=False` drops a final duration fragment that never reached its target.
- Walking a directory is the caller's loop. Each file keeps its own meters and its own `*MM`. See `docs/guides/transform-documents.md` and `examples/cut_directory.py`.

### Fixed

- A slice that starts after the first measure reprinted clef, key, and meter only for spines that had those tokens. A `**kern`/`**dynam` file then had short rows and would not load. Every exported spine keeps its column. A spine with no signature in that row is `*`.

## 1.11.0 (2026-12-14)

1.10.0 was never published: its changes went out as 1.11.0. FARISTOL 1.0's `**kern`, on which the survey's
fixes were checked, was written by mOOsicae 0.61.18.

### Added

- **`**mens` support.** `**mens` spines are parsed with mOOsicae's combined `**kern`/`**mens`
  grammar, vendored verbatim in `kern/kernMensSpine*.g4`, so kernpy and mOOsicae read `**mens`
  alike; before, no mensural note parsed. The mensural duration (figure, perfection, coloration,
  dot) is one subtoken as written, ligature and tie marks are kept, custodes, signa congruentiae,
  layout marks and multirests are read. See `docs/concepts/humdrum-mens.md`.
- Round-trip tests over real `**mens` data: the Willi Apel examples of mOOsicae and two SEILS
  files; `KERNPY_MENS_CORPUS=<dir>` runs them over a whole corpus (all 180 `**mens` files of
  SEILS pass).
- CLI: `--recursive` for `--ekern2kern` and `--kern2ekern` on a directory.
- **Signifiers in any order**, as Humdrum allows (Craig Sapp's humlib and Verovio find each one
  anywhere in a token): `**kern` `a4`, `r2`, `cc#8`, `#8cc`, `qc`; `**mens` `s~id`, `aS`, `sa~`, `sa:`.
  The export writes kernpy's canonical order (`4a`, `si~d`). Done in the grammar shared with mOOsicae
  (`kern/kernSpineParser.g4` rule by rule, `kern/kernMensSpine*.g4` verbatim), which reads a `**mens`
  cell from its own entry rule, `startMens`: the spine type decides what `L`, `S`, `M`, `m`, `X`, `u`,
  `p` and `i` mean, and in `**mens` an `L` or `J` after the figure is a beam (`UaL`).
- `+` altera in `**mens`, and `**kern` `z` (sforzando), `,` (breath), `u`/`v` (bowing), `o`
  (harmonic), `H`/`h` (glissando), `R` (unpitched), `Q` (gruppetto) and the user-assignable `@`, `+`,
  `|` as note decorations.
- `test/test_mens_muret.py`: MuRET's own `**mens` semantic encodings (678 staves holding every
  distinct cell of its 9,948) must be read as mOOsicae reads them, note by note;
  `KERNPY_MURET_CSV=<csv>` parses all 9,948. `test/resources/mens/reference/`: `**mens` in Sapp's
  syntax, signifiers in several orders.

### Fixed

- **What a survey of about a million `**kern` pages found** (C. Peñarrubia, 2026-12; regression tests in
  `test/test_survey_2026_12.py`):
  - A cell the grammar read only in part lost the rest without a warning (`*Xbrackettup` read as `*`, `*>1, 3`
    as `*>1`): the whole cell must now be read. Tandem interpretations the grammar does not model (`*tacet`,
    `*15ma`, `*X15ma`, `*15ba`, `*X15ba`, `*Xbrackettup`, any `*<name>`) and section labels with spaces are kept
    as written; anything else that is not read whole is an error, kept as an `ErrorToken` and reported.
  - `=-` (invisible barline) is kept, with its `-`, on any barline type (`=:|!-`); its row used to vanish.
    Barlines with more than two `=` (`====`) are kept as written: Verovio's `iohumdrum.cpp` reads any
    barline that starts with `==` as a final barline, so the extra `=` carry no meaning and nothing is lost.
  - Each note of a chord keeps its own ties, slurs, articulations and other signs (`4d] 4g` stays so; it was
    `4d] 4g]`, which ties the G too). The stem and the beams are the chord's and still go on every note.
  - Doubled signs are kept: `^^` is a heavy accent and `::` an arpeggio across the staves of a system, not
    a repeated `^` or `:` (Verovio's `iohumdrum.cpp`: the heavy-accent slot for `^^`, `addArpeggio` for `::`).
  - `basicKern` / `basicExtendedKern` keep every note of a chord with signs (it kept only the first).
  - A `"` at the start of a field (`"u-` in `**text`) no longer opens a CSV quote that swallowed the
    following lines: files are read with `quoting=csv.QUOTE_NONE`.

- `kp.load`/`kp.loads` with the default `raise_on_errors=False` raised on the first cell the grammar
  rejected, so the documented `(document, errors)` pair never came back. The cell is kept as an
  `ErrorToken` (exported verbatim) and reported in `errors`; with `raise_on_errors=True` a
  `ValueError` is raised.
- `from_measure`/`to_measure` exports lost the opening barline and gained the first token (or the
  whole) of the next measure. They now export exactly the asked measures.
- A null token in a non-`**kern` spine no longer opens a phantom first measure in scores that start
  with `=1`.
- Exports that start in the middle of a score rebuilt a spine split once per resulting spine
  (`*^ *^`) and wrote the columns of spines filtered out by `spine_types`.
- `kp.merge` put the data of one spine under another spine's header when the headers differed and
  `raise_on_header_mismatch=False`; both merge strategies now refuse it with `ValueError`
  (`Document.add` raises `ValueError` too).
- The CLI crashed when converting a directory (`find_files()` took no `recursive` argument).
- A `**mens` perfection mark written after the coloration (`s~id`) was read as a note decoration
  and lost; it is now read as the perfection mark (`si~d`).
- A `**kern` cell was cut short at the first signifier the grammar did not know (`z`, `,`, `u`, `|`,
  `@`...) and the rest of it silently dropped, chord notes included: `(4.GGGz 4.GGz` lost its second
  note. Such cells are read whole now; fixtures that had recorded the loss were updated.
- The parsers never bailed out of their fast SLL prediction (`parser.errHandler` was set, and the
  runtime reads `parser._errHandler`), so SLL's mistakes were recovered silently. Parsing is now the
  standard two stages: SLL bailing at the first error, then full LL, which reports.
