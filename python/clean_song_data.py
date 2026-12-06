
import json
import csv
import re
import unicodedata
from pathlib import Path
from wordfreq import zipf_frequency

# Resolve directories relative to this script
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

INPUT_FILE = DATA_DIR / "songs_output.json"

GENRES = ["pop", "hip-hop", "edm", "country", "rock"]

# Minimum percentage of words that must be English
ENGLISH_THRESHOLD = 0.50

# Minimum wordfreq score to consider a word English
ENGLISH_WORD_MIN_FREQUENCY = 2.0


def clean_lyrics(lyrics):
    """
    Lowercase lyrics, remove timestamps and background lyrics, parenthetical content,
    punctuation, carriage returns, musical notes, and unsupported symbols.
    Preserve foreign-language letters and Unicode characters.
    """

    # Remove carriage returns
    lyrics = lyrics.replace("\r", "")

    # Remove parentheses and all text inside them (including nested parentheses)
    while re.search(r"\([^()]*\)", lyrics):
        lyrics = re.sub(r"\([^()]*\)", "", lyrics)

    # Lowercase
    lyrics = lyrics.lower()

    # Remove timestamps such as [00:14.40]
    lyrics = re.sub(r"\[\d{2}:\d{2}\.\d+\]", "", lyrics)

    # Normalize Unicode while preserving accented characters
    lyrics = unicodedata.normalize("NFC", lyrics)

    cleaned_lines = []

    for line in lyrics.split("\n"):
        cleaned_chars = []

        for char_index, char in enumerate(line):
            category = unicodedata.category(char)

            # Preserve letters, numbers, whitespace
            if char.isalnum() or char.isspace():
                cleaned_chars.append(char)

            # Preserve apostrophes only between letters
            elif char in ("'", "’"):
                previous_is_letter = (
                    char_index > 0 and line[char_index - 1].isalpha()
                )
                next_is_letter = (
                    char_index + 1 < len(line)
                    and line[char_index + 1].isalpha()
                )

                if previous_is_letter and next_is_letter:
                    cleaned_chars.append(char)
                else:
                    cleaned_chars.append(" ")

            # Preserve combining marks (for foreign characters)
            elif category.startswith("M"):
                cleaned_chars.append(char)

            # Replace other punctuation and symbols with spaces
            else:
                cleaned_chars.append(" ")

        # Collapse consecutive spaces
        cleaned_line = " ".join("".join(cleaned_chars).split())

        cleaned_lines.append(cleaned_line)

    # Remove empty lines
    cleaned_lines = [line for line in cleaned_lines if line.strip()]

    return "\n".join(cleaned_lines)


def get_english_percentage(lyrics):
    """
    Estimate the percentage of lyric words that are English.

    A word is considered English if wordfreq recognizes it
    with an English frequency score of at least 2.0.
    """

    words = re.findall(
        r"[^\W\d_]+(?:['’][^\W\d_]+)*",
        lyrics.lower(),
        flags=re.UNICODE
    )

    if not words:
        return 0.0

    english_words = sum(
        1 for word in words
        if zipf_frequency(word, "en") >= ENGLISH_WORD_MIN_FREQUENCY
    )

    return english_words / len(words)


def main():
    # Load original JSON
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        songs = json.load(file)

    original_count = len(songs)

    # Remove songs with empty lyrics
    songs_with_lyrics = [
        song for song in songs
        if song.get("lyrics", "").strip()
    ]

    empty_count = original_count - len(songs_with_lyrics)

    print(f"\nRemoved {empty_count} songs with no lyrics.")

    # Clean lyrics
    for song in songs_with_lyrics:
        song["lyrics"] = clean_lyrics(song["lyrics"])

    # Remove songs that become empty after cleaning
    songs_with_lyrics = [
        song for song in songs_with_lyrics
        if song["lyrics"].strip()
    ]

    # Calculate English percentages and remove songs below threshold
    songs = []
    removed_songs = []

    for song in songs_with_lyrics:
        english_percentage = get_english_percentage(song["lyrics"])

        if english_percentage >= ENGLISH_THRESHOLD:
            songs.append(song)
        else:
            removed_songs.append((song, english_percentage))

    # Print removed songs
    print(
        f"\nRemoved {len(removed_songs)} songs with less than "
        f"{ENGLISH_THRESHOLD:.0%} English lyrics:"
    )

    for song, percentage in removed_songs:
        title = song.get("track_name", "Unknown title")
        artists = song.get("artists", "Unknown artist")

        print(
            f"  {title} - {artists} "
            f"({percentage:.1%} English)"
        )

    print(f"\nSongs remaining: {len(songs)}")
    print(f"Total songs originally: {original_count}")

    # Process each genre
    for genre in GENRES:
        genre_songs = [
            song for song in songs
            if song.get("track_genre", "").lower() == genre
        ]

        # JSON output
        json_filename = DATA_DIR / f"{genre}_output.json"

        with open(json_filename, "w", encoding="utf-8") as file:
            json.dump(
                genre_songs,
                file,
                ensure_ascii=False,
                indent=2
            )

        # CSV output
        csv_filename = DATA_DIR / f"{genre}_output.csv"

        if genre_songs:
            with open(
                csv_filename,
                "w",
                encoding="utf-8-sig",
                newline=""
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=genre_songs[0].keys()
                )

                writer.writeheader()
                writer.writerows(genre_songs)

        else:
            # Still create an empty CSV with headers
            with open(
                csv_filename,
                "w",
                encoding="utf-8-sig",
                newline=""
            ) as file:
                writer = csv.writer(file)
                writer.writerow(songs[0].keys() if songs else [])

        # TXT output: all lyrics for this genre
        txt_filename = DATA_DIR / f"{genre}_lyrics.txt"

        with open(txt_filename, "w", encoding="utf-8") as file:
            for song in genre_songs:
                file.write(song["lyrics"])
                file.write("\n")

        print(f"{genre}: {len(genre_songs)} songs processed")

    # Combined TXT output: all lyrics from all genres
    combined_txt_filename = DATA_DIR / "songs_lyrics.txt"

    with open(combined_txt_filename, "w", encoding="utf-8") as file:
        for song in songs:
            file.write(song["lyrics"])
            file.write("\n")

    print("\nFinished generating all genre files.")


if __name__ == "__main__":
    main()
