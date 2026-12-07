
import json
import csv
from pathlib import Path
from collections import Counter

# Project directories
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

# Input files
GENRES = {
    "edm": "edm_song_summary.json",
    "country": "country_song_summary.json",
    "rock": "rock_song_summary.json",
    "pop": "pop_song_summary.json",
    "hip_hop": "hip-hop_song_summary.json",
}

# Output files
JSON_OUTPUT = DATA_DIR / "overall_summary.json"
CSV_OUTPUT = DATA_DIR / "overall_summary.csv"

# Metrics to calculate percentiles for
METRICS = {
    "total_words": "total_words",
    "unique_words": "unique_words",
    "total_lines": "total_lines",
    "repeated_line_percentage": "repeated_line_percentage",
    "words_per_line": "words_per_line",
    "repeated_word_percentage": "repeated_word_percentage",
    "exact_rhyme_percentage": "exact_rhyme_percentage",
    "slant_rhyme_percentage": "slant_rhyme_percentage",
    "total_rhyme_percentage": "total_rhyme_percentage",
}


def percentile(values, percentile_value):
    """
    Calculate a percentile using linear interpolation.

    Matches the default inclusive method used by NumPy.
    Does not require NumPy.
    """

    if not values:
        return 0

    values = sorted(values)

    if len(values) == 1:
        return values[0]

    position = (len(values) - 1) * percentile_value

    lower_index = int(position)
    upper_index = min(lower_index + 1, len(values) - 1)

    fraction = position - lower_index

    return (
        values[lower_index] * (1 - fraction)
        + values[upper_index] * fraction
    )


def calculate_song_metrics(song):
    """
    Calculate percentages and derived metrics for an individual song.
    """

    total_words = song.get("total_words", 0)
    total_lines = song.get("total_lines", 0)

    repeated_lines = song.get("repeated_lines", 0)
    repeated_word_lines = song.get("repeated_word_lines", 0)
    exact_rhyme_lines = song.get("exact_rhyme_lines", 0)
    slant_rhyme_lines = song.get("slant_rhyme_lines", 0)

    repeated_percentage = (
        (repeated_lines / total_lines) * 100
        if total_lines > 0 else 0
    )

    words_per_line = (
        total_words / total_lines
        if total_lines > 0 else 0
    )

    repeated_word_percentage = (
        (repeated_word_lines / total_lines) * 100
        if total_lines > 0 else 0
    )

    exact_percentage = (
        (exact_rhyme_lines / total_lines) * 100
        if total_lines > 0 else 0
    )

    slant_percentage = (
        (slant_rhyme_lines / total_lines) * 100
        if total_lines > 0 else 0
    )

    total_rhyme_percentage = (
        (
            (
                repeated_word_lines
                + exact_rhyme_lines
                + slant_rhyme_lines
            ) / total_lines
        ) * 100
        if total_lines > 0 else 0
    )

    return {
        "total_words": total_words,
        "unique_words": song.get("unique_words", 0),
        "total_lines": total_lines,
        "repeated_line_percentage": repeated_percentage,
        "words_per_line": words_per_line,
        "repeated_word_percentage": repeated_word_percentage,
        "exact_rhyme_percentage": exact_percentage,
        "slant_rhyme_percentage": slant_percentage,
        "total_rhyme_percentage": total_rhyme_percentage,
    }


def load_genre_songs(file_path):
    """Load song summaries from a JSON file."""

    with open(file_path, "r", encoding="utf-8") as file:
        songs = json.load(file)

    if not isinstance(songs, list):
        raise ValueError(
            f"Expected a JSON array of songs in {file_path}"
        )

    return songs


def main():

    print("Starting overall genre summary analysis...\n")

    results = []

    for genre, filename in GENRES.items():

        file_path = DATA_DIR / filename

        print(f"Processing {genre.upper()}...")

        songs = load_genre_songs(file_path)

        song_count = len(songs)

        # Calculate individual song metrics
        song_metrics = [
            calculate_song_metrics(song)
            for song in songs
        ]

        # Genre summary
        genre_summary = {
            "genre": genre,
            "song_count": song_count,
        }

        # Calculate percentiles for each metric
        for metric in METRICS:

            values = [
                song[metric]
                for song in song_metrics
            ]

            genre_summary[f"{metric}_p25"] = round(
                percentile(values, 0.25), 4
            )

            genre_summary[f"{metric}_p50"] = round(
                percentile(values, 0.50), 4
            )

            genre_summary[f"{metric}_p75"] = round(
                percentile(values, 0.75), 4
            )

        results.append(genre_summary)

        print(f"  Songs analyzed: {song_count:,}")

    # Save JSON
    with open(JSON_OUTPUT, "w", encoding="utf-8") as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False
        )

    # CSV columns
    fieldnames = [
        "genre",
        "song_count",
    ]

    for metric in METRICS:

        fieldnames.extend([
            f"{metric}_p25",
            f"{metric}_p50",
            f"{metric}_p75",
        ])

    # Save CSV
    with open(
        CSV_OUTPUT,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    # Print summary
    print("\nOverall summary analysis complete!")

    print(f"\nJSON: {JSON_OUTPUT}")
    print(f"CSV:  {CSV_OUTPUT}")

    print("\nSongs analyzed by genre:")

    for result in results:

        print(
            f"{result['genre'].upper():10} "
            f"{result['song_count']:,} songs"
        )


if __name__ == "__main__":
    main()
