import numpy as np

from app.language import Guesser, named_in


def ask(client, **body):
    return client.post("/playlist", json=body).json()


def languages(reply):
    return {t["language"] for t in reply["tracks"]}


def test_a_playlist_stays_in_the_seeds_language(client):
    r = ask(client, seeds=[1022])
    assert len(r["tracks"]) == 10 and languages(r) == {"hi"}
    assert r["language"] == {"names": ["Hindi"], "only": True}


def test_unless_asked_not_to(client):
    r = ask(client, seeds=[1022], any_language=True)
    assert len(languages(r)) > 1 and r["language"]["only"] is False


def test_two_seeds_bring_both_languages(client):
    for mode in ("blend", "journey"):
        r = ask(client, seeds=[1022, 1000], mode=mode)
        assert languages(r) <= {"hi", "en"} and r["language"]["names"] == ["Hindi", "English"]


def test_a_blend_is_shared_out_evenly(client):
    r = ask(client, seeds=[1022, 1000])
    assert [t["language"] for t in r["tracks"]] == ["hi", "en"] * 5
    r = ask(client, seeds=[1022, 1000, 1001], k=10)
    assert sum(t["language"] == "hi" for t in r["tracks"]) == 4  # the first seed takes the odd one


def test_too_few_songs_in_a_language(client):
    r = ask(client, seeds=[1079])
    assert len(r["tracks"]) == 10 and r["language"] == {"names": ["Marathi"], "only": False}


def test_an_outside_song_gets_a_language(client):
    r = ask(client, seeds=[77])  # Apple calls it Bollywood
    assert languages(r) == {"hi"}


def test_a_vibe_search_can_name_a_language(client):
    tracks = client.post("/vibe", json={"text": "sad Hindi song"}).json()["tracks"]
    assert {t["language"] for t in tracks} == {"hi"}


def test_languages_are_read_from_a_search():
    assert named_in("sad Hindi or PUNJABI songs") == ["hi", "pa"]
    assert named_in("french house") == []


def test_the_artist_tips_the_guess():
    songs = [dict(artist="Singer & Friend", apple_genre="Pop", language=c) for c in ["ta"] * 6 + ["hi"]]
    songs += [dict(artist="Other", apple_genre="Pop", language="hi")] * 40
    g = Guesser(songs, dict(codes=np.array(["hi", "ta"]), weights=np.zeros((3, 2)), bias=np.zeros(2)))
    assert g.guess(np.zeros(3), "Singer", "Pop") == "ta"
    assert g.guess(np.zeros(3), "Nobody Known", "Pop") == "hi"
