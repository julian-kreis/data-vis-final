
import json
import csv
import re
from pathlib import Path
from collections import Counter

# Project directories
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

# Input files
GENRES = {
    "edm": "edm_lyrics.txt",
    "country": "country_lyrics.txt",
    "rock": "rock_lyrics.txt",
    "pop": "pop_lyrics.txt",
    "hip_hop": "hip-hop_lyrics.txt",
}

ALL_SONGS_FILE = "songs_lyrics.txt"

# Output files
JSON_OUTPUT = DATA_DIR / "word_freq.json"
CSV_OUTPUT = DATA_DIR / "word_freq.csv"

TOP_WORDS = 500

# Match Unicode words, preserving contractions.
WORD_PATTERN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)


def get_word_counts(file_path):
    """Read a lyrics file and return its word frequencies and total word count."""

    with open(file_path, "r", encoding="utf-8") as file:
        lyrics = file.read().lower()

    words = WORD_PATTERN.findall(lyrics)

    return Counter(words), len(words)


def main():

    print("Starting word frequency analysis...\n")

    # Overall word frequencies
    overall_counts, overall_total = get_word_counts(
        DATA_DIR / ALL_SONGS_FILE
    )

    # Genre-specific word frequencies
    genre_counts = {}
    genre_totals = {}

    for genre, filename in GENRES.items():

        file_path = DATA_DIR / filename

        counts, total = get_word_counts(file_path)

        genre_counts[genre] = counts
        genre_totals[genre] = total

        print(
            f"{genre.upper():10} "
            f"{total:,} total words | "
            f"{len(counts):,} unique words"
        )

    print(f"\nOverall: {overall_total:,} total words")
    print(f"Unique words: {len(overall_counts):,}")

    # Get the 500 most frequently occurring words overall.
    # Alphabetical ordering breaks ties.
    top_words = sorted(
        overall_counts.items(),
        key=lambda item: (-item[1], item[0])
    )[:TOP_WORDS]

    results = []

    for word, overall_count in top_words:

        entry = {
            "word": word,
            "overall_count": overall_count,
        }

        # Genre occurrence counts
        for genre in GENRES:
            entry[f"{genre}_count"] = genre_counts[genre][word]

        # Genre frequency per 10,000 words
        genre_frequencies = {}

        for genre in GENRES:

            total_words = genre_totals[genre]
            count = genre_counts[genre][word]

            frequency = (
                (count / total_words) * 10000
                if total_words > 0
                else 0
            )

            genre_frequencies[genre] = frequency

            entry[f"{genre}_per_10000_words"] = round(
                frequency, 4
            )

        # Compare each genre against the average of the other four genres
        for genre in GENRES:

            other_genres = [
                other_genre
                for other_genre in GENRES
                if other_genre != genre
            ]

            other_average = sum(
                genre_frequencies[other_genre]
                for other_genre in other_genres
            ) / len(other_genres)

            ratio = (
                genre_frequencies[genre] / other_average
                if other_average > 0
                else None
            )

            entry[f"{genre}_vs_other_genres_ratio"] = (
                round(ratio, 4)
                if ratio is not None
                else None
            )

        results.append(entry)

    # Save JSON
    with open(JSON_OUTPUT, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4, ensure_ascii=False)

    # CSV column ordering
    fieldnames = [
        "word",
        "overall_count",
    ]

    for genre in GENRES:
        fieldnames.append(f"{genre}_count")

    for genre in GENRES:
        fieldnames.append(f"{genre}_per_10000_words")

    for genre in GENRES:
        fieldnames.append(f"{genre}_vs_other_genres_ratio")

    # Save CSV
    with open(CSV_OUTPUT, "w", encoding="utf-8-sig", newline="") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    # Summary
    print("\nWord frequency analysis complete!")

    print(f"\nTop {len(results)} words saved.")

    print(f"JSON: {JSON_OUTPUT}")
    print(f"CSV:  {CSV_OUTPUT}")

    print("\nTop 10 words:")

    for index, entry in enumerate(results[:10], start=1):

        print(
            f"{index:2}. {entry['word']:<15} "
            f"{entry['overall_count']:,}"
        )


if __name__ == "__main__":
    main()
