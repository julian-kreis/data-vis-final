import pandas as pd

df = pd.read_csv("hf://datasets/maharshipandya/spotify-tracks-dataset/dataset.csv")

max_songs = 300
genres = ['pop', 'hip-hop', 'edm', 'country', 'rock']

filtered_df = df.loc[
    (df['popularity'] > 60)
    & df['track_genre'].isin(genres),
    ['track_id', 'track_name', 'track_genre', 'popularity'],
].dropna(subset=['track_id', 'track_name'])

filtered_df = (
    filtered_df.sort_values('popularity', ascending=False)
    .drop_duplicates(subset=['track_id', 'track_genre'])
)

results = (
    filtered_df.groupby('track_genre', sort=False)
    .head(max_songs)
    .drop(columns='popularity')
)

results.to_json('output.json')
results.to_csv('output.csv')

print(results['track_genre'].value_counts())
print(results)

