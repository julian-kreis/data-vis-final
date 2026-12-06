from pathlib import Path
import pandas as pd
from lrclib import LrcLibAPI
from lrclib.exceptions import NotFoundError, RateLimitError
import time

# Resolve directories relative to this script
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

# Ensure output directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv("hf://datasets/maharshipandya/spotify-tracks-dataset/dataset.csv")

max_songs = 1000
genres = ['pop', 'hip-hop', 'edm', 'country', 'rock']

filtered_df = df.loc[
    (df['popularity'] > 30)
    & df['track_genre'].isin(genres),
    [
        'track_id',
        'track_name',
        'track_genre',
        'popularity',
        'artists',
        'album_name',
        'duration_ms',
    ],
].dropna(
    subset=[
        'track_id',
        'track_name',
        'artists',
        'album_name',
        'duration_ms',
    ]
)

filtered_df = (
    filtered_df.sort_values('popularity', ascending=False)
    .drop_duplicates(subset=['track_id', 'track_genre'])
)

selected_tracks = (
    filtered_df.groupby('track_genre', sort=False)
    .head(max_songs)
)

results = selected_tracks[
    ['track_id', 'track_name', 'track_genre', 'artists']
].copy()

print(results['track_genre'].value_counts())

#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#

api = LrcLibAPI(user_agent="lyric_cor/0.0.1")

found_lyrics = []

for _, track in selected_tracks.iterrows():
    artists = [artist.strip() for artist in track['artists'].split(';')]

    try:
        for attempt in range(5):
            try:
                lyrics = api.get_lyrics(
                    track_name=track['track_name'],
                    artist_name=', '.join(artists),
                    album_name=track['album_name'],
                    duration=int(track['duration_ms'] / 1000),
                )

            except RateLimitError as error:
                if attempt == 4:
                    raise

                try:
                    retry_after = float(error.headers.get('Retry-After', ''))
                except (ValueError, TypeError):
                    retry_after = 0.0

                delay = max(retry_after, 2 ** (attempt + 2))
                print(f"Rate limited; retrying in {delay:g} seconds.")
                time.sleep(delay)

            else:
                break

        time.sleep(1)

    except NotFoundError:
        print(f"Lyrics not found: {track['track_name']}")
        found_lyrics.append('')

    else:
        found_lyrics.append(
            lyrics.synced_lyrics or lyrics.plain_lyrics or ''
        )

results['lyrics'] = found_lyrics

# Save outputs to root/data
csv_path = DATA_DIR / "songs_output.csv"
json_path = DATA_DIR / "songs_output.json"

results.to_csv(csv_path, index=False)
results.to_json(json_path, orient='records', force_ascii=False)

print(f"\nSaved CSV: {csv_path}")
print(f"Saved JSON: {json_path}")