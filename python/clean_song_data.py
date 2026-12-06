# remove songs with no lyrics ("lyrics": "")
# lowercase all lyrics and remove punctuation, paranthesis, \r
# replace "♪", "﻿", and any other symbols with empty space (MAKE SURE FOREIGN CHARACTERS ARE PRESERVED)
# keeping all other original data, seperate into 5 seperate files,
# both csv and json (pop_output.csv and pop_output.json, hip-hop_output.csv
# and hip-hop_output.json, edm_output.csv and edm_output.json, country_output.csv
# and country_output.json, rock_output.csv and rock_output.json)
# for each of the 5 genres, additionally create create a raw txt
# file containing all lyrics for that genre (pop_lyrics.txt, hip-hop_lyrics.txt,
# edm_lyrics.txt, country_lyrics.txt, rock_lyrics.txt). These lyrics should just
# be every word with a space between it and the next word for every song.
# The \n should still be maintained between each line, including between the end
# of one song and the start of the next.

import json
import csv
import re
import unicodedata
from pathlib import Path

# Resolve directories relative to this script
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

INPUT_FILE = DATA_DIR / "songs_output.json"

GENRES = ["pop", "hip-hop", "edm", "country", "rock"]


def clean_lyrics(lyrics):
    """
    Lowercase lyrics, remove timestamps, punctuation, parentheses,
    carriage returns, musical notes, and unsupported symbols.
    Preserve foreign-language letters and Unicode characters.
    """

    # Remove carriage returns
    lyrics = lyrics.replace("\r", "")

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

            # Remove other punctuation and symbols
            else:
                cleaned_chars.append(" ")

        # Collapse consecutive spaces
        cleaned_line = " ".join("".join(cleaned_chars).split())

        cleaned_lines.append(cleaned_line)

    return "\n".join(cleaned_lines)


def main():
    # Load original JSON
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        songs = json.load(file)

    # Remove songs with empty lyrics
    songs = [
        song for song in songs
        if song.get("lyrics", "").strip()
    ]

    # Clean lyrics
    for song in songs:
        song["lyrics"] = clean_lyrics(song["lyrics"])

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

        # TXT output: all lyrics, preserving line breaks
        txt_filename = DATA_DIR / f"{genre}_lyrics.txt"

        with open(txt_filename, "w", encoding="utf-8") as file:
            for song in genre_songs:
                file.write(song["lyrics"])
                file.write("\n")

        print(f"{genre}: {len(genre_songs)} songs processed")

    print("\nFinished generating all genre files.")


if __name__ == "__main__":
    main()