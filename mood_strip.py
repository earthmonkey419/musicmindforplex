"""
Data for the mood strip on The Collection page. Read-only.

Each scrobble gets a temperature (1 = cool, 6 = hot) from its track's
tags, or from the artist's average when the song itself isn't in the
library. Tag scores live in mood_scores.py.
"""
import sqlite3
from collections import defaultdict
from datetime import datetime

from mood_scores import GENRE_SCORES, MOOD_SCORES


def _mean(values):
    return sum(values) / len(values)


def strip_data(conn):
    """
    days:  [[YYYY-MM-DD, sum of temperatures, scored plays], ...]
    hours: [[YYYY-MM, hour 0-23, sum of temperatures, scored plays], ...]
    """
    mood, genre = defaultdict(list), defaultdict(list)
    for key, tag in conn.execute("SELECT rating_key, tag FROM track_tags"):
        tag = (tag or "").strip().lower()
        if tag in MOOD_SCORES:
            mood[key].append(MOOD_SCORES[tag])
        elif tag in GENRE_SCORES:
            genre[key].append(GENRE_SCORES[tag])

    track_temp, known, by_artist = {}, set(), defaultdict(list)
    for key, artist, real_artist in conn.execute(
            "SELECT rating_key, artist, real_artist FROM tracks"):
        known.add(key)
        scores = mood.get(key) or genre.get(key)
        if not scores:
            continue
        track_temp[key] = _mean(scores)
        name = (real_artist or artist or "").strip().lower()
        if name not in ("", "va", "various artists"):
            by_artist[name].append(track_temp[key])
    artist_temp = {name: _mean(v) for name, v in by_artist.items()}

    try:
        scrobbles = conn.execute(
            "SELECT timestamp, artist, rating_key FROM lastfm_scrobbles")
    except sqlite3.OperationalError:
        return {"days": [], "hours": []}  # Last.fm never synced

    days = defaultdict(lambda: [0.0, 0])
    hours = defaultdict(lambda: [0.0, 0])
    for ts, artist, key in scrobbles:
        if key in known:
            temp = track_temp.get(key)
        else:
            temp = artist_temp.get((artist or "").strip().lower())
        if temp is None:
            continue
        when = datetime.fromtimestamp(ts)
        for total in (days[when.date()], hours[(when.strftime("%Y-%m"), when.hour)]):
            total[0] += temp
            total[1] += 1

    return {
        "days": [[day.isoformat(), round(t, 3), n]
                 for day, (t, n) in sorted(days.items())],
        "hours": [[month, hour, round(t, 3), n]
                  for (month, hour), (t, n) in sorted(hours.items())],
    }
