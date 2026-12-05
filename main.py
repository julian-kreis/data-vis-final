import pandas as pd
from lrclib import LrcLibAPI
from lrclib.exceptions import NotFoundError, RateLimitError
import time

df = pd.read_csv("hf://datasets/maharshipandya/spotify-tracks-dataset/dataset.csv")

max_songs = 300
genres = ['pop', 'hip-hop', 'edm', 'country', 'rock']

filtered_df = df.loc[
    (df['popularity'] > 60)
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

#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#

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
                except ValueError:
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
        found_lyrics.append(lyrics.synced_lyrics or lyrics.plain_lyrics or '')

results['lyrics'] = found_lyrics
results.to_csv('songs_output.csv', index=False)
results.to_json('songs_output.json', orient='records', force_ascii=False)
