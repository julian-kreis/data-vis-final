
# If on Windows, run this in PowerShell before running the script:
# $env:PYTHONUTF8 = "1"

import csv
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import pronouncing
from panphon.distance import Distance

# Resolve directories relative to this script
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

GENRES = ["pop", "hip-hop", "edm", "country", "rock"]

# Initialize Panphon once
PHONETIC_DISTANCE = Distance()

# Threshold for normalized phonetic distance on slant rhymes lower = more strict.
SLANT_RHYME_THRESHOLD = 0.35

# Only compare lines within this many positions of each other.
MAX_RHYME_LINE_DISTANCE = 3

# Marker for lines without rhyme partners
NO_RHYME = "x"

# ARPABET to IPA conversion (preserving unstressed schwa and rhotic stress)
ARPABET_TO_IPA = {
    "AA": "ɑ",
    "AE": "æ",
    "AH": "ʌ",
    "AH0": "ə",
    "AO": "ɔ",
    "AW": "aʊ",
    "AY": "aɪ",
    "B": "b",
    "CH": "tʃ",
    "D": "d",
    "DH": "ð",
    "EH": "ɛ",
    "ER": "ɝ",
    "ER0": "ɚ",
    "EY": "eɪ",
    "F": "f",
    "G": "ɡ",
    "HH": "h",
    "IH": "ɪ",
    "IY": "i",
    "JH": "dʒ",
    "K": "k",
    "L": "l",
    "M": "m",
    "N": "n",
    "NG": "ŋ",
    "OW": "oʊ",
    "OY": "ɔɪ",
    "P": "p",
    "R": "ɹ",
    "S": "s",
    "SH": "ʃ",
    "T": "t",
    "TH": "θ",
    "UH": "ʊ",
    "UW": "u",
    "V": "v",
    "W": "w",
    "Y": "j",
    "Z": "z",
    "ZH": "ʒ",
}

VOWEL_BASES = {
    "AA",
    "AE",
    "AH",
    "AO",
    "AW",
    "AY",
    "EH",
    "ER",
    "EY",
    "IH",
    "IY",
    "OW",
    "OY",
    "UH",
    "UW",
}

CONSONANT_MANNER = {
    "P": "stop",
    "B": "stop",
    "T": "stop",
    "D": "stop",
    "K": "stop",
    "G": "stop",
    "CH": "affricate",
    "JH": "affricate",
    "F": "fricative",
    "V": "fricative",
    "TH": "fricative",
    "DH": "fricative",
    "S": "fricative",
    "Z": "fricative",
    "SH": "fricative",
    "ZH": "fricative",
    "M": "nasal",
    "N": "nasal",
    "NG": "nasal",
    "L": "liquid",
    "R": "liquid",
}


def _strip_stress(phone: str) -> str:
    """Remove ARPABET lexical stress digits from a phone token."""
    return phone.rstrip("012")

def _codas_compatible(phones1: list[str], phones2: list[str]) -> bool:
    """
    Check ending consonants when both rhyme endings have trailing consonants.

    Mixed vowel-final vs. consonant-final endings are not auto-rejected;
    they pass through to phonetic distance thresholding.
    """
    c1 = (
        _strip_stress(phones1[-1])
        if len(phones1) > 1 and _strip_stress(phones1[-1]) not in VOWEL_BASES
        else None
    )

    c2 = (
        _strip_stress(phones2[-1])
        if len(phones2) > 1 and _strip_stress(phones2[-1]) not in VOWEL_BASES
        else None
    )

    # Only enforce consonant matching/manner when both endings close with a consonant
    if c1 is None or c2 is None:
        return True

    if c1 == c2:
        return True

    m1 = CONSONANT_MANNER.get(c1)
    m2 = CONSONANT_MANNER.get(c2)

    return m1 is not None and m1 == m2


@lru_cache(maxsize=None)
def get_word_pronunciations(word):
    """
    Get all unique CMU pronunciation rhyme endings for a word.

    If the complete word has no pronunciation, progressively remove
    its first character and retry, stopping when three characters remain.
    """
    word = word.lower()

    for i in range(max(1, len(word) - 2)):
        candidate = word[i:]
        pronunciations = pronouncing.phones_for_word(candidate)

        if pronunciations:
            rhymes = []

            for pronunciation in pronunciations:
                rhyme_part = pronouncing.rhyming_part(pronunciation)

                if rhyme_part:
                    rhymes.append(rhyme_part)

            return tuple(dict.fromkeys(rhymes))

    return ()


def arpabet_to_ipa(phones):
    """Convert an ARPABET pronunciation string into IPA."""
    ipa = []

    for phone in phones.split():
        if phone in ARPABET_TO_IPA:
            ipa.append(ARPABET_TO_IPA[phone])
        else:
            base = _strip_stress(phone)

            if base in ARPABET_TO_IPA:
                ipa.append(ARPABET_TO_IPA[base])

    return "".join(ipa)


@lru_cache(maxsize=None)
def _words_rhyme_cached(word1, word2):
    """
    Cached implementation of the word rhyme comparison.

    Word order is normalized by words_rhyme() before this
    function is called.
    """
    rhymes1 = get_word_pronunciations(word1)
    rhymes2 = get_word_pronunciations(word2)

    if not rhymes1 or not rhymes2:
        return None

    def _exact_rhyme_match(rhyme1, rhyme2):
        p1 = [_strip_stress(phone) for phone in rhyme1.split()]
        p2 = [_strip_stress(phone) for phone in rhyme2.split()]

        # Compare the final two phonemes, ignoring stress.
        return p1[-2:] == p2[-2:]

    if any(
        _exact_rhyme_match(r1, r2)
        for r1 in rhymes1
        for r2 in rhymes2
    ):
        return "exact"

    # Strict slant rhyme comparison
    best_distance = float("inf")

    for r1 in rhymes1:
        p1 = r1.split()

        if len(p1) < 2 or _strip_stress(p1[0]) not in VOWEL_BASES:
            continue

        ipa1 = arpabet_to_ipa(r1)

        if not ipa1:
            continue

        for r2 in rhymes2:
            p2 = r2.split()

            if len(p2) < 2 or _strip_stress(p2[0]) not in VOWEL_BASES:
                continue

            if not _codas_compatible(p1, p2):
                continue

            ipa2 = arpabet_to_ipa(r2)

            if not ipa2:
                continue

            try:
                distance = PHONETIC_DISTANCE.feature_edit_distance_div_maxlen(
                    ipa1,
                    ipa2,
                )

                best_distance = min(best_distance, distance)

            except (ValueError, ZeroDivisionError):
                continue

    if best_distance <= SLANT_RHYME_THRESHOLD:
        return "slant"

    return None


def words_rhyme(word1, word2):
    """
    Determine whether two words rhyme.

    Returns:
        "exact" if their pronunciation endings match.
        "slant" if their phonetic distance is sufficiently small and
            vowel/coda constraints are satisfied.
        None if they do not rhyme.

    Exact rhymes always take priority over slant rhymes.
    Word order is normalized before the cache lookup.
    """
    word1 = word1.lower()
    word2 = word2.lower()

    # Normalize cache key so reversed word pairs share a result
    if word1 > word2:
        word1, word2 = word2, word1

    return _words_rhyme_cached(word1, word2)


def extract_ending_word(line):
    """Extract the final word of a lyric line."""
    words = re.findall(
        r"[^\W\d_]+(?:['’][^\W\d_]+)*",
        line,
        flags=re.UNICODE,
    )

    if not words:
        return None

    return words[-1].lower()



def get_rhyme_data(lines):
    """
    Analyze rhyme relationships between line endings.

    Repeated-word occurrences are paired one-to-one with different-word
    exact-rhyme partners. Closest pairings take priority, with ties
    resolved in favor of the earlier line.

    Counting rules:
        - Each line counts once in its assigned category.
        - Repeated-word occurrences matched to a different-word exact
          rhyme partner count as exact rhymes.
        - Unmatched repeated-word occurrences count as repeated words.
        - Slant rhymes exclude exact-rhyme and repeated-word lines.
        - Only compare lines within MAX_RHYME_LINE_DISTANCE.
    """
    ending_words = [extract_ending_word(line) for line in lines]

    exact_pairs = []
    slant_pairs = []
    repeated_pairs = []

    exact_indices = set()
    slant_indices = set()
    repeated_word_indices = set()

    # Find rhyme relationships between line endings.
    for i in range(len(ending_words)):
        if not ending_words[i]:
            continue

        for j in range(
            i + 1,
            min(i + MAX_RHYME_LINE_DISTANCE + 1, len(ending_words))
        ):
            if not ending_words[j]:
                continue

            # Identical ending words are tracked separately.
            if ending_words[i] == ending_words[j]:
                repeated_pairs.append((i, j))
                continue

            rhyme_type = words_rhyme(
                ending_words[i],
                ending_words[j]
            )

            if rhyme_type == "exact":
                exact_pairs.append((i, j))

            elif rhyme_type == "slant":
                slant_pairs.append((i, j))
                slant_indices.update((i, j))

    # Group repeated occurrences by ending word.
    repeated_word_groups = {}

    for i, word in enumerate(ending_words):
        if word:
            repeated_word_groups.setdefault(word, []).append(i)

    # Identify all repeated-word occurrences.
    all_repeated_indices = {
        index
        for pair in repeated_pairs
        for index in pair
    }

    # Match repeated occurrences to different-word exact-rhyme partners.
    # This matching is ONLY used to determine which repeated occurrences
    # count as exact rhymes rather than repeated words.
    matched_indices = set()

    candidate_pairs = sorted(
        (
            (i, j)
            for i, j in exact_pairs
            if i in all_repeated_indices or j in all_repeated_indices
        ),
        key=lambda pair: (pair[1] - pair[0], pair[0], pair[1])
    )

    for i, j in candidate_pairs:
        if i in matched_indices or j in matched_indices:
            continue

        matched_indices.update((i, j))

    # Repeated occurrences not matched to a different-word exact
    # rhyme partner remain classified as repeated words.
    repeated_word_indices = all_repeated_indices - matched_indices

    # Every non-repeated endpoint of an exact pair counts as exact.
    # Matched repeated endpoints also count as exact.
    exact_indices = {
        index
        for pair in exact_pairs
        for index in pair
        if index not in all_repeated_indices
    } | matched_indices

    # Slant lines exclude exact and repeated lines.
    slant_indices -= exact_indices
    slant_indices -= repeated_word_indices

    # Count each category.
    repeated_word_lines = len(repeated_word_indices)
    exact_rhyme_lines = len(exact_indices)
    slant_rhyme_lines = len(slant_indices)

    total_rhyme_lines = (
        repeated_word_lines
        + exact_rhyme_lines
        + slant_rhyme_lines
    )

    # Union-find for building exact rhyme groups.
    parent = list(range(len(lines)))

    def find(x):
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    def union(a, b):
        root_a = find(a)
        root_b = find(b)

        if root_a != root_b:
            parent[root_b] = root_a

    # Build groups using only accepted exact-rhyme pairs.
    for i, j in exact_pairs:
        if i in exact_indices and j in exact_indices:
            union(i, j)

    exact_groups = {}

    for i in exact_indices:
        root = find(i)
        exact_groups.setdefault(root, []).append(i)

    # Assign letters to exact groups.
    def group_label(index):
        label = ""

        while True:
            label = chr(ord("A") + index % 26) + label
            index = index // 26 - 1

            if index < 0:
                return label

    sorted_groups = sorted(
        exact_groups.values(),
        key=lambda group: min(group)
    )

    exact_labels = {}

    for group_number, group in enumerate(sorted_groups):
        label = group_label(group_number)

        for member in group:
            exact_labels[member] = label

    # Find which exact groups each slant-only line connects to.
    slant_connections = {}

    for i, j in slant_pairs:
        if i not in exact_indices and j in exact_indices:
            slant_connections.setdefault(i, set()).add(exact_labels[j])

        if j not in exact_indices and i in exact_indices:
            slant_connections.setdefault(j, set()).add(exact_labels[i])

    # Build connected components among slant-only lines.
    slant_only_indices = slant_indices

    slant_parent = list(range(len(lines)))

    def slant_find(x):
        if slant_parent[x] != x:
            slant_parent[x] = slant_find(slant_parent[x])
        return slant_parent[x]

    def slant_union(a, b):
        root_a = slant_find(a)
        root_b = slant_find(b)

        if root_a != root_b:
            slant_parent[root_b] = root_a

    for i, j in slant_pairs:
        if i in slant_only_indices and j in slant_only_indices:
            slant_union(i, j)

    slant_groups = {}

    for i in slant_only_indices:
        root = slant_find(i)
        slant_groups.setdefault(root, []).append(i)

    # Build repeated-word groups for unmatched occurrences.
    repeated_groups = {}

    for i in repeated_word_indices:
        repeated_groups.setdefault(ending_words[i], []).append(i)

    # Initialize scheme with NA labels.
    scheme = [
        f"{NO_RHYME} {word}" if word else NO_RHYME
        for word in ending_words
    ]

    # Assign exact rhyme labels.
    for i, label in exact_labels.items():
        scheme[i] = f"{label} {ending_words[i]}"

    # Assign slant rhyme labels.
    next_slant_label = len(sorted_groups)

    for group in sorted(
        slant_groups.values(),
        key=lambda group: min(group)
    ):
        connected_labels = set()

        for member in group:
            connected_labels.update(slant_connections.get(member, set()))

        if connected_labels:
            label = "S" + "/".join(sorted(connected_labels))
        else:
            label = "S" + group_label(next_slant_label)
            next_slant_label += 1

        for member in group:
            scheme[member] = f"{label} {ending_words[member]}"

    # Assign repeated-word labels.
    sorted_repeated_groups = sorted(
        repeated_groups.values(),
        key=lambda group: min(group)
    )

    for group_number, group in enumerate(sorted_repeated_groups):
        label = "R" + group_label(group_number)

        for member in group:
            scheme[member] = f"{label} {ending_words[member]}"

    return (
        scheme,
        repeated_word_lines,
        exact_rhyme_lines,
        slant_rhyme_lines,
        total_rhyme_lines,
    )



def summarize_song(song):
    """Generate statistics and rhyme scheme for one song."""
    lyrics = song.get("lyrics", "")

    # Only count nonempty lines
    lines = [
        line.strip()
        for line in lyrics.splitlines()
        if line.strip()
    ]

    # Extract words, preserving internal apostrophes
    words = re.findall(
        r"[^\W\d_]+(?:['’][^\W\d_]+)*",
        lyrics,
        flags=re.UNICODE,
    )

    # Count repeated lines
    normalized_lines = [
        " ".join(line.casefold().split())
        for line in lines
    ]

    line_counts = Counter(normalized_lines)

    # Count occurrences beyond the first
    repeated_lines = sum(
        count - 1
        for count in line_counts.values()
        if count > 1
    )

    # Analyze rhyme scheme and counts
    (
        rhyming,
        repeated_word_lines,
        exact_rhyme_lines,
        slant_rhyme_lines,
        total_rhyme_lines,
    ) = get_rhyme_data(lines)

    # Keep original metadata except lyrics
    summary = {
        key: value
        for key, value in song.items()
        if key != "lyrics"
    }

    # Add summary statistics
    summary.update({
        "total_words": len(words),
        "unique_words": len(set(word.casefold() for word in words)),
        "total_lines": len(lines),
        "repeated_lines": repeated_lines,
        "repeated_word_lines": repeated_word_lines,
        "exact_rhyme_lines": exact_rhyme_lines,
        "slant_rhyme_lines": slant_rhyme_lines,
        "total_rhyme_lines": total_rhyme_lines,
        "rhyming": rhyming,
    })

    return summary


def write_csv(filename, data, fieldnames):
    """Write data to CSV, including headers for empty datasets."""
    with open(
        filename,
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        if data:
            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames,
            )

            writer.writeheader()
            writer.writerows(data)

        else:
            writer = csv.writer(file)
            writer.writerow(fieldnames)


def main():
    """Generate summary JSON and CSV files for every genre."""
    # Process each existing cleaned genre JSON
    for genre in GENRES:
        input_filename = DATA_DIR / f"{genre}_output.json"

        if not input_filename.exists():
            print(f"{genre}: input file not found, skipping")
            continue

        # Read cleaned genre JSON
        with open(
            input_filename,
            "r",
            encoding="utf-8",
        ) as file:
            genre_songs = json.load(file)

        # Generate summaries
        summaries = [summarize_song(song) for song in genre_songs]

        # JSON summary output
        summary_json_filename = DATA_DIR / f"{genre}_song_summary.json"

        with open(
            summary_json_filename,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                summaries,
                file,
                ensure_ascii=False,
                indent=2,
            )

        # CSV summary output
        summary_csv_filename = DATA_DIR / f"{genre}_song_summary.csv"

        if summaries:
            summary_fieldnames = list(summaries[0].keys())

        else:
            summary_fieldnames = [
                "total_words",
                "unique_words",
                "total_lines",
                "repeated_lines",
                "repeated_word_lines",
                "exact_rhyme_lines",
                "slant_rhyme_lines",
                "total_rhyme_lines",
                "rhyming",
            ]

        write_csv(
            summary_csv_filename,
            summaries,
            summary_fieldnames,
        )

        print(f"{genre}: {len(summaries)} song summaries generated")

    print("\nFinished generating all song summaries.")


if __name__ == "__main__":
    main()
