# Guide: Transform Documents

Learn how to filter, modify, transpose, and export customized versions of your scores.

## Filter by Spine Type

Keep only the musical information you need:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Export only kern spines (notes, no lyrics)
kp.dump(doc, 'notes_only.krn',
        spine_types=['**kern'])

# Export kern and text together
kp.dump(doc, 'with_lyrics.krn',
        spine_types=['**kern', '**text'])

# Export all dynamics
kp.dump(doc, 'with_dynamics.krn',
        spine_types=['**kern', '**dynam'])
```

## Filter by Token Category

Control which types of musical information are exported:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Export without decorations (articulations, such as staccato)
kp.dump(doc, 'no_articulations.krn',
        exclude={kp.TokenCategory.DECORATION})

# Export without dynamics
kp.dump(doc, 'no_dynamics.krn',
        exclude={kp.TokenCategory.DYNAMICS})

# Export only core musical content
kp.dump(doc, 'core_only.krn',
        include={kp.TokenCategory.CORE,
                 kp.TokenCategory.SIGNATURES,
                 kp.TokenCategory.BARLINES})

# Complex: Export pitches and durations only
kp.dump(doc, 'notes_and_durations.krn',
        include={kp.TokenCategory.PITCH,
                 kp.TokenCategory.DURATION,
                 kp.TokenCategory.REST,
                 kp.TokenCategory.BARLINES})
```

## Select Specific Spines by Index

Work with specific instruments or voices:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Export first two spines
kp.dump(doc, 'soprano_alto.krn',
        spine_ids=[0, 1])

# Export just the middle spine
kp.dump(doc, 'middle.krn',
        spine_ids=[1])

# Export 1st and 3rd spine
kp.dump(doc, 'outer_voices.krn',
        spine_ids=[0, 2])
```

## Select Measure Ranges

Extract specific sections of the score:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Export first 10 measures
kp.dump(doc, 'intro.krn',
        from_measure=1,
        to_measure=10)

# Export measures 20-40
kp.dump(doc, 'middle_section.krn',
        from_measure=20,
        to_measure=40)

# Export from measure 50 to the end
last_measure = doc.measures_count()
kp.dump(doc, 'ending.krn',
        from_measure=50,
        to_measure=last_measure)
```

## Cut a score into similar lengths

`kp.ranges` returns inclusive `(start, end)` measure numbers. You pass those numbers to `kp.dump`. A measure lasts as long as the meter in force on the `**kern` spines. `*M4/4` at quarter = 60 is 4 seconds. `*M3/4` at the same tempo is 3 seconds, so the same target takes more bars.

`duration` is that many seconds, or a function you write that returns the next target. The distribution and the seed belong to your code. kernpy does not choose a shape, does not keep a seed, and does not import `random`, NumPy, or matplotlib. It calls your function once per fragment and uses the number you return. Create the generator outside the function. A generator created inside the function starts again on every fragment.

`count` is how many files one score becomes. `tempo` replaces every `*MM`. Leave it out to use the mark in the score. `offset` skips whole bars that start before that many seconds. A file with no `**kern` spine can still be split with `count`. `duration` and `offset` need a `**kern` spine.

Cuts stay on barlines, so a fragment can run past the duration you asked for by less than one bar. `dump` reprints `*M` at the start of a slice and does not reprint an earlier `*MM`. When you measure a fragment you wrote out, pass the same tempo you used for the cut.

```python
import kernpy as kp

# chor009.krn is 4/4 at *MM60. Eight seconds is two bars.
chorale, _ = kp.load('test/resources/legacy/chor009.krn')
for start, end in kp.ranges(chorale, duration=8):
    kp.dump(chorale, f'chorale_{start}-{end}.krn', from_measure=start, to_measure=end)

# divertimento-quartet.krn is 3/4 at *MM70. The same eight seconds takes four bars.
divertimento, _ = kp.load('test/resources/mozart/divertimento-quartet.krn')
print(kp.ranges(divertimento, duration=8)[0])  # (1, 4)

# 5901766.krn changes meter and has no *MM, so pass the tempo.
fantasia, _ = kp.load('test/resources/grandstaff/5901766.krn')
print(kp.ranges(fantasia, duration=8, tempo=60)[0])  # (1, 2)
print(len(kp.ranges(fantasia, count=4)))  # 4
```

A distribution is any zero-argument function. The seed stays in your generator:

```python
import random
import numpy as np

length = random.Random(0)
kp.ranges(chorale, duration=lambda: length.uniform(8, 16))

phase = random.Random(1)
kp.ranges(chorale, duration=8, offset=lambda: phase.uniform(0, 4))

# triangular is another standard-library shape
shape = random.Random(1)
kp.ranges(divertimento, duration=lambda: shape.triangular(4, 12, 8))

# NumPy is not a kernpy dependency. The same hook accepts a Generator.
bitgen = np.random.default_rng(0)
kp.ranges(divertimento, duration=lambda: float(bitgen.uniform(4, 9)))
normal = np.random.default_rng(1)
kp.ranges(fantasia, tempo=60, duration=lambda: float(normal.normal(20, 2)))
```

`count` on a file that has only `**dynam` groups the barlines. It does not read a meter:

```python
dynam, _ = kp.load('test/resources/fragments/scores/dynam_four.krn')
kp.ranges(dynam, count=2)  # [(1, 2), (3, 4)]
```

## Cut every kern file in a directory

`kp.ranges` cuts one document. Walking a directory is your loop. Each file keeps its own meters and its own `*MM`. The arguments you pass are the only thing the files share. Point the loop at `scores/`, or at a folder that already holds the chorale, the divertimento, and the fantasia:

```text
test/resources/legacy/chor009.krn              *M4/4  *MM60
test/resources/mozart/divertimento-quartet.krn *M3/4  *MM70
test/resources/grandstaff/5901766.krn          meters change, no *MM
```

The distribution and the seed belong to your code. kernpy calls your function and uses the number it returns. Create each generator once, outside the function. Outside the file loop, one generator is one sequence across the whole directory. Inside the loop, with the same seed, every file draws the same opening samples. Inside the function, every fragment starts the sequence again.

Pass exactly one of `duration` and `count`. These are the differences that change the cut:

| Input | What changes |
|---|---|
| `duration=12` | Every fragment is asked for 12 seconds. Each file uses its own `*MM`. A file with no `*MM` raises. |
| `duration=12, tempo=60` | The same request, and `tempo` overwrites every `*MM`, including a file that has none. |
| `lambda: uniform(8, 16)` | A new target for every fragment. `triangular`, `expovariate`, and `betavariate` are the same kind of function. |
| NumPy `uniform`, `normal`, `integers` | The same hook. kernpy does not import NumPy. A draw that is not greater than 0 raises, so redraw in your function. |
| `count=5` | Five fragments of this score. With `**kern` they share audio time. Without `**kern`, `count` groups barlines and `duration` raises. |
| `offset=4` | Drop bars that start before 4 seconds. A callable is sampled once per file, not once per fragment. |
| `keep_tail=False` | Drop a last duration fragment that never reached its target. `count` always keeps the remaining bars. |
| Same seed inside the loop | Every file starts from the same draws. |
| One seed outside the loop | The draws continue from file to file. |

A cut stays on a barline, so a fragment can run past the request by less than one bar. The last fragment of a score can be shorter. A slice reprints the clef, key, and meter in force, with one column per spine. A spine that has no signature, such as `**dynam`, keeps its column as `*`, so the fragment loads again. `dump` does not reprint an earlier `*MM`.

```python
import random
from pathlib import Path

import numpy as np
import kernpy as kp

source_dir = Path('scores')
output_dir = Path('fragments')

# One sequence for the whole directory. The seeds live here, not in kernpy.
uniform = random.Random(0)
triangular = random.Random(1)
spread = random.Random(2)
phase = random.Random(3)
numpy_uniform = np.random.default_rng(0)
numpy_normal = np.random.default_rng(1)
numpy_integers = np.random.default_rng(2)


def positive_normal():
    draw = float(numpy_normal.normal(16, 2))
    return draw if draw > 0 else 16


def write_cuts(document, path, mode, cuts):
    mode_dir = output_dir / mode
    mode_dir.mkdir(parents=True, exist_ok=True)
    for start, end in cuts:
        kp.dump(
            document,
            mode_dir / f'{path.stem}_{start}-{end}.krn',
            from_measure=start,
            to_measure=end,
        )


for path in sorted(source_dir.glob('*.krn')):
    document, errors = kp.load(path)
    if not kp.spine_types(document, headers=['**kern']):
        write_cuts(document, path, 'count_no_kern', kp.ranges(document, count=4))
        continue

    # The score's own *MM. chor009 stays at 60, the divertimento at 70.
    # 5901766.krn has no *MM, so this call raises and the file is skipped.
    try:
        write_cuts(document, path, 'fixed_12', kp.ranges(document, duration=12))
    except ValueError:
        pass

    # tempo= overwrites every *MM and supplies one for a file that has none.
    write_cuts(document, path, 'fixed_12_tempo_60', kp.ranges(document, duration=12, tempo=60))
    write_cuts(
        document, path, 'uniform_8_16',
        kp.ranges(document, tempo=60, duration=lambda: uniform.uniform(8, 16)),
    )
    write_cuts(
        document, path, 'triangular_8_20_12',
        kp.ranges(document, tempo=60, duration=lambda: triangular.triangular(8, 20, 12)),
    )
    write_cuts(
        document, path, 'exponential_mean_12',
        kp.ranges(document, tempo=60, duration=lambda: spread.expovariate(1 / 12)),
    )
    write_cuts(
        document, path, 'beta_around_the_middle',
        kp.ranges(document, tempo=60, duration=lambda: 8 + 16 * spread.betavariate(2, 2)),
    )
    write_cuts(
        document, path, 'numpy_uniform_6_10',
        kp.ranges(document, tempo=60, duration=lambda: float(numpy_uniform.uniform(6, 10))),
    )
    write_cuts(
        document, path, 'numpy_normal_16_2',
        kp.ranges(document, tempo=60, duration=positive_normal),
    )
    write_cuts(
        document, path, 'numpy_integers_8_to_16',
        kp.ranges(document, tempo=60, duration=lambda: int(numpy_integers.integers(8, 17))),
    )
    # Offset is one draw per file. Duration keeps drawing per fragment.
    write_cuts(
        document, path, 'uniform_after_an_offset',
        kp.ranges(
            document,
            tempo=60,
            offset=lambda: phase.uniform(0, 8),
            duration=lambda: uniform.uniform(8, 16),
        ),
    )
    write_cuts(document, path, 'count_5', kp.ranges(document, count=5, tempo=60))
    write_cuts(
        document, path, 'fixed_30_drop_short_tail',
        kp.ranges(document, duration=30, tempo=60, keep_tail=False),
    )
```

`glob('*.krn')` is the directory itself. `rglob('*.krn')` walks its subfolders too. To give every file the same opening draws, build the generator inside the loop:

```python
for path in sorted(source_dir.glob('*.krn')):
    document, _ = kp.load(path)
    per_file = random.Random(0)
    kp.ranges(document, tempo=60, duration=lambda: per_file.uniform(8, 16))
```

## Transpose Pitches

Transposition is one of the most powerful transformations:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Transpose up a perfect 4th
transposed_up = doc.to_transposed('P4', 'up')
kp.dump(transposed_up, 'transposed_up_P4.krn')

# Transpose down a major 2nd
transposed_down = doc.to_transposed('M2', 'down')
kp.dump(transposed_down, 'transposed_down_M2.krn')

# Common intervals:
# P1 = Unison
# m2/M2 = Minor/Major 2nd
# m3/M3 = Minor/Major 3rd
# P4 = Perfect 4th
# P5 = Perfect 5th
# m6/M6 = Minor/Major 6th
# m7/M7 = Minor/Major 7th
# P8 = Octave
```

### See All Available Intervals

```python
import kernpy as kp

print("Available intervals:")
print(kp.AVAILABLE_INTERVALS)

# Or use in transposition:
doc, _ = kp.load('score.krn')
for interval in kp.AVAILABLE_INTERVALS[:5]:
    transposed = doc.to_transposed(interval, 'up')
    kp.dump(transposed, f'transposed_{interval}.krn')
```

## Combine Multiple Transformations

The real power comes from combining transformations:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# 1. Keep only kern and text spines
# 2. Remove decorations
# 3. Extract measures 10-20
# 4. Transpose up a major 3rd
doc = doc.to_transposed('M3', 'up')

kp.dump(doc, 'custom.krn',
        spine_types=['**kern', '**text'],
        exclude={kp.TokenCategory.DECORATION},
        from_measure=10,
        to_measure=20)
```

## Change Encoding Format

Export in different formats:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Normalized kern (standard, default)
kp.dump(doc, 'standard.krn',
        encoding=kp.Encoding.normalizedKern)

# Extended kern (shows token structure)
kp.dump(doc, 'extended.ekrn',
        encoding=kp.Encoding.eKern)

# Agnostic kern (clef-independent pitches)
kp.dump(doc, 'agnostic.akrn',
        encoding=kp.Encoding.agnosticKern)

# Basic kern (simplified, core elements only)
kp.dump(doc, 'basic.krn',
        encoding=kp.Encoding.bKern)
```

## Working with the Full Transformation Pipeline

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Step 1: Load document
print(f"Original: {doc.measures_count()} measures, {doc.get_spine_count()} spines")

# Step 2: Transpose
doc_transposed = doc.to_transposed('P5', 'up')

# Step 3: Export with multiple filters
kp.dump(doc_transposed, 'variation.krn',
        spine_types=['**kern'],
        exclude={kp.TokenCategory.DYNAMICS},
        from_measure=doc.get_first_measure(),
        to_measure=min(doc.measures_count(), doc.get_first_measure() + 25),
        encoding=kp.Encoding.eKern)

print("Transformation complete!")
```

## Practical Workflows

### Create Different Arrangements

```python
import kernpy as kp
from pathlib import Path

doc, _ = kp.load('original.krn')

# First spine only; adjust the spine id to match the line you want.
kp.dump(doc, 'soprano_only.krn', spine_ids=[0])

# SATB arrangement
kp.dump(doc, 'full_satb.krn')

# Keyboard score (treble and bass)
# This depends on your specific document structure
kp.dump(doc, 'keyboard.krn', spine_ids=[0, 3])
```

### Generate Transpositions for Different Keys

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Generate versions in multiple keys
keys = [('unison', 'P1'), ('up major 2nd', 'M2'), 
        ('up major 3rd', 'M3'), ('up perfect 4th', 'P4')]

for key_name, interval in keys:
    transposed = doc.to_transposed(interval, 'up')
    kp.dump(transposed, f'transposed_{key_name.replace(" ", "_")}.krn')

print("Transposition variations created!")
```

### Simplify Complex Scores

```python
import kernpy as kp

doc, _ = kp.load('complex_score.krn')

# Remove all articulations and dynamics
kp.dump(doc, 'simplified.krn',
        exclude={
            kp.TokenCategory.DECORATION,
            kp.TokenCategory.DYNAMICS,
            kp.TokenCategory.FINGERING
        })
```

### Mix sum and difference of sets of tokens
```python
import kernpy as kp

doc, _ = kp.load('score.krn')

kp.dump(doc, 'only_notes_and_rests_without_alterations.krn',
        include={kp.TokenCategory.NOTE_REST},
        exclude={kp.TokenCategory.ALTERATION})
```

### Use preloaded token categories
```python
import kernpy as kp

doc, _ = kp.load('score.krn')
kp.dump(doc, 'simplified_with_bekern.krn',
        include={kp.BEKERN_CATEGORIES}
        headers=['**kern'])
```


### Create Study Scores

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Extract a section with specific instruments
measures = (doc.get_first_measure(), doc.get_first_measure() + 8)

kp.dump(doc, 'study_excerpt.krn',
        spine_types=['**kern'],  # Notes only
        from_measure=measures[0],
        to_measure=measures[1])
```

## String Export

Get transformed content as a string:

```python
import kernpy as kp

doc, _ = kp.load('score.krn')

# Export as string with transformations
content = kp.dumps(doc,
                   spine_types=['**kern'],
                   encoding=kp.Encoding.eKern)

print(content)

# Or save to a variable and process further
lines = content.split('\n')
filtered_lines = [l for l in lines if not l.startswith('*')]
```

## Summary

You now know how to:

1. Filter spines and tokens by type or category
2. Select specific measures
3. Transpose pitches in different intervals
4. Change encoding formats
5. Combine multiple transformations
6. Create variations and arrangements

## Next Steps

- **Build batch workflows?** — See [Build Pipelines](build-pipelines.md)
- **Learn about token categories?** — See [Token Categories](../concepts/token-categories.md)
- **Understand encodings better?** — See [Encodings](../concepts/encodings.md)
