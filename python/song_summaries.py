
# If on Windows, run this in PowerShell before running the script:
# $env:PYTHONUTF8 = "1"

import json
import csv
import re

import pronouncing
from panphon.distance import Distance

from collections import Counter
from functools import lru_cache
from pathlib import Path


# Resolve directories relative to this script
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

GENRES = ["pop", "hip-hop", "edm", "country", "rock"]


# Initialize Panphon once
PHONETIC_DISTANCE = Distance()

# Maximum normalized phonetic distance for a slant rhyme.
# Lower values are stricter and reduce false positives.
SLANT_RHYME_THRESHOLD = 0.35

# Only compare lines within this many positions of each other.
MAX_RHYME_LINE_DISTANCE = 3

# Marker for lines without rhyme partners
NO_RHYME = "NA"


# ARPABET to IPA conversion
ARPABET_TO_IPA = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ",
    "AW": "aʊ", "AY": "aɪ", "B": "b", "CH": "tʃ",
    "D": "d", "DH": "ð", "EH": "ɛ", "ER": "ɝ",
    "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h",
    "IH": "ɪ", "IY": "i", "JH": "dʒ", "K": "k",
    "L": "l", "M": "m", "N": "n", "NG": "ŋ",
    "OW": "oʊ", "OY": "ɔɪ", "P": "p", "R": "ɹ",
    "S": "s", "SH": "ʃ", "T": "t", "TH": "θ",
    "UH": "ʊ", "UW": "u", "V": "v", "W": "w",
    "Y": "j", "Z": "z", "ZH": "ʒ"
}


@lru_cache(maxsize=None)
def get_word_pronunciations(word):
    """
    Get all CMU pronunciation rhyme endings for a word.

    Results are cached because the same words occur repeatedly
    throughout songs and across the dataset.
    """

    pronunciations = pronouncing.phones_for_word(word.lower())

    return tuple(
        rhyme_part
        for pronunciation in pronunciations
        if (rhyme_part := pronouncing.rhyming_part(pronunciation))
    )


def arpabet_to_ipa(phones):
    """Convert an ARPABET pronunciation into IPA."""

    ipa = []

    for phone in phones.split():
        phone = phone.rstrip("012")

        if phone in ARPABET_TO_IPA:
            ipa.append(ARPABET_TO_IPA[phone])

    return "".join(ipa)


@lru_cache(maxsize=None)
def _words_rhyme_cached(word1, word2):
    """
    Cached implementation of the word rhyme comparison.

    Word order is normalized by words_rhyme() before this
    function is called.
    """

    pronunciations1 = get_word_pronunciations(word1)
    pronunciations2 = get_word_pronunciations(word2)

    if not pronunciations1 or not pronunciations2:
        return None

    # Identical CMU rhyme endings indicate an exact rhyme
    if set(pronunciations1).intersection(pronunciations2):
        return "exact"

    # Convert pronunciation endings to IPA
    ipa_pronunciations1 = [
        arpabet_to_ipa(rhyme)
        for rhyme in pronunciations1
    ]

    ipa_pronunciations2 = [
        arpabet_to_ipa(rhyme)
        for rhyme in pronunciations2
    ]

    ipa_pronunciations1 = [
        ipa for ipa in ipa_pronunciations1 if ipa
    ]

    ipa_pronunciations2 = [
        ipa for ipa in ipa_pronunciations2 if ipa
    ]

    if not ipa_pronunciations1 or not ipa_pronunciations2:
        return None

    # Find the closest pronunciation pair.
    # Multiple pronunciations are supported.
    best_distance = float("inf")

    for ipa1 in ipa_pronunciations1:
        for ipa2 in ipa_pronunciations2:

            try:
                distance = (
                    PHONETIC_DISTANCE.feature_edit_distance_div_maxlen(
                        ipa1,
                        ipa2
                    )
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
        "slant" if their phonetic distance is sufficiently small.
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
        flags=re.UNICODE
    )

    if not words:
        return None

    return words[-1].lower()


def get_rhyme_data(lines):
    """
    Analyze rhyme relationships between line endings.

    Exact rhyme groups:
        A, B, C, ...

    Slant rhyme groups:
        sa, sb, sc, ...

    Lines without rhyme partners:
        NA

    Rules:
        - Only compare lines within MAX_RHYME_LINE_DISTANCE.
        - Exact rhyme groups are assigned before slant groups.
        - Exact groups require every pair to be an exact rhyme.
        - Slant groups allow both exact and slant relationships.
        - Every pair in a group must have a rhyme relationship.
        - A slant group must contain at least one slant relationship.
        - A line can only belong to one group.
    """

    if not lines:
        return [], 0, 0

    # Extract each line's ending word
    ending_words = [
        extract_ending_word(line)
        for line in lines
    ]

    # Store pairwise relationships
    rhyme_types = {}

    for i in range(len(lines)):

        if ending_words[i] is None:
            continue

        # Only compare lines within the configured distance
        end_index = min(
            i + MAX_RHYME_LINE_DISTANCE + 1,
            len(lines)
        )

        for j in range(i + 1, end_index):

            if ending_words[j] is None:
                continue

            rhyme_type = words_rhyme(
                ending_words[i],
                ending_words[j]
            )

            if rhyme_type is not None:
                rhyme_types[(i, j)] = rhyme_type

    def get_pair_type(i, j):
        """Retrieve the rhyme relationship between two line indices."""

        if i > j:
            i, j = j, i

        return rhyme_types.get((i, j))

    def build_complete_link_groups(indices, allowed_types):
        """
        Build groups where every pair of members has an allowed
        rhyme relationship.

        For exact groups, allowed_types is {"exact"}.

        For slant groups, allowed_types is {"exact", "slant"}.

        Groups are built greedily. When multiple groups are
        compatible, the largest compatible group is preferred.
        Ties are resolved by first appearance.

        Slant groups are filtered afterward to ensure that each
        retained group contains at least one slant relationship.
        """

        groups = []

        for i in indices:

            compatible_groups = []

            for group_index, members in enumerate(groups):

                # Every existing member must rhyme with this line
                if all(
                    get_pair_type(i, member) in allowed_types
                    for member in members
                ):
                    compatible_groups.append(group_index)

            if compatible_groups:

                # Prefer the largest compatible group.
                # Ties are resolved by first appearance.
                best_group = max(
                    compatible_groups,
                    key=lambda index: len(groups[index])
                )

                groups[best_group].append(i)

            else:
                groups.append([i])

        return groups

    def has_slant_relationship(group):
        """
        Check whether a group contains at least one slant pair.

        This prevents groups containing only exact relationships
        from being labeled as slant groups.
        """

        for i in range(len(group)):
            for j in range(i + 1, len(group)):

                if get_pair_type(group[i], group[j]) == "slant":
                    return True

        return False

    # Only consider lines with an identifiable ending word
    valid_indices = [
        i
        for i, word in enumerate(ending_words)
        if word is not None
    ]

    # ---------------------------------------------------------
    # 1. Build exact rhyme groups first
    # ---------------------------------------------------------

    exact_groups = build_complete_link_groups(
        valid_indices,
        {"exact"}
    )

    # Only groups containing at least two lines count as rhymes
    exact_groups = [
        group
        for group in exact_groups
        if len(group) >= 2
    ]

    # Lines assigned to exact groups cannot join slant groups
    exact_members = {
        member
        for group in exact_groups
        for member in group
    }

    # ---------------------------------------------------------
    # 2. Build mixed exact/slant groups from remaining lines
    # ---------------------------------------------------------

    remaining_indices = [
        i
        for i in valid_indices
        if i not in exact_members
    ]

    # Mixed groups can contain both exact and slant relationships.
    # Every pair must still rhyme.
    mixed_groups = build_complete_link_groups(
        remaining_indices,
        {"exact", "slant"}
    )

    # Retain only groups with at least one slant relationship.
    # Groups containing only exact relationships are not slant groups.
    slant_groups = [
        group
        for group in mixed_groups
        if len(group) >= 2 and has_slant_relationship(group)
    ]

    # ---------------------------------------------------------
    # 3. Assign scheme labels
    # ---------------------------------------------------------

    def number_to_letter(number):
        """
        Convert an integer to letters.

        Examples:
            0  -> A
            25 -> Z
            26 -> AA
            27 -> AB
        """

        result = ""

        while True:
            result = chr(65 + number % 26) + result
            number = number // 26 - 1

            if number < 0:
                break

        return result

    scheme = [NO_RHYME] * len(lines)

    # Assign exact rhyme groups first
    for group_number, group in enumerate(exact_groups):

        label = number_to_letter(group_number)

        for member in group:
            scheme[member] = label

    # Assign slant rhyme groups separately.
    # The "s" prefix distinguishes them from exact groups.
    for group_number, group in enumerate(slant_groups):

        label = "s" + number_to_letter(group_number).lower()

        for member in group:
            scheme[member] = label

    # ---------------------------------------------------------
    # 4. Calculate counts from the final scheme
    # ---------------------------------------------------------

    exact_rhyme_lines = sum(
        1
        for label in scheme
        if label != NO_RHYME and label.isupper()
    )

    slant_rhyme_lines = sum(
        1
        for label in scheme
        if label.startswith("s")
    )

    return scheme, exact_rhyme_lines, slant_rhyme_lines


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
        flags=re.UNICODE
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
    rhyming, exact_rhyme_lines, slant_rhyme_lines = (
        get_rhyme_data(lines)
    )

    # Keep original metadata except lyrics
    summary = {
        key: value
        for key, value in song.items()
        if key != "lyrics"
    }

    # Add summary statistics
    summary.update({
        "total_words": len(words),
        "unique_words": len(
            set(word.casefold() for word in words)
        ),
        "total_lines": len(lines),
        "repeated_lines": repeated_lines,
        "exact_rhyme_lines": exact_rhyme_lines,
        "slant_rhyme_lines": slant_rhyme_lines,
        "rhyming": rhyming
    })

    return summary


def write_csv(filename, data, fieldnames):
    """Write data to CSV, including headers for empty datasets."""

    with open(
        filename,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        if data:
            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames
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
            encoding="utf-8"
        ) as file:
            genre_songs = json.load(file)

        # Generate summaries
        summaries = [
            summarize_song(song)
            for song in genre_songs
        ]

        # JSON summary output
        summary_json_filename = (
            DATA_DIR / f"{genre}_song_summary.json"
        )

        with open(
            summary_json_filename,
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                summaries,
                file,
                ensure_ascii=False,
                indent=2
            )

        # CSV summary output
        summary_csv_filename = (
            DATA_DIR / f"{genre}_song_summary.csv"
        )

        if summaries:
            summary_fieldnames = list(summaries[0].keys())

        else:
            summary_fieldnames = [
                "total_words",
                "unique_words",
                "total_lines",
                "repeated_lines",
                "exact_rhyme_lines",
                "slant_rhyme_lines",
                "rhyming"
            ]

        write_csv(
            summary_csv_filename,
            summaries,
            summary_fieldnames
        )

        print(
            f"{genre}: {len(summaries)} song summaries generated"
        )

    print("\nFinished generating all song summaries.")


if __name__ == "__main__":
    main()
