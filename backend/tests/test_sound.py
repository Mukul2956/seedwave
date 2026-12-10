import numpy as np

from app.sound import BUCKETS, Ear, grams, join, word_logits


def ear(**styles):
    p = dict(clap_mean=np.zeros(2), effnet_mean=np.zeros(2), matrix=np.eye(4, 3), mood_weights=np.zeros((4, 2)), mood_bias=np.zeros(2),
             idf=np.ones(BUCKETS), word_weights=np.zeros((BUCKETS, 2)), word_bias=np.zeros(2))
    return Ear(p, dict(names=np.array(list(styles)), counts=np.array([9] * len(styles)), vectors=np.array(list(styles.values())).reshape(-1, 3)))


def song(artist="Nobody", title="x"):
    return dict(title=title, album="", artist=artist, lead=artist)


def test_vectors_have_length_one():
    e = ear()
    assert np.isclose(np.linalg.norm(e.vector(e.features(np.ones(2), np.ones(2)), song())), 1)


def test_a_song_leans_towards_its_artists_style():
    e = ear(singer=[0.0, 0.0, 1.0])
    x = e.features(np.array([1.0, 0]), np.array([0, 1.0]))
    assert e.vector(x, song("Singer & Friend"))[2] > e.vector(x, song())[2] + 0.3


def test_words_in_a_title_set_the_mood():
    e = ear()
    at, _ = grams("bhajan")
    e.p["word_weights"][at, 1] = 5
    plain, holy = (word_logits(t, e.p) for t in ("tu jaane na", "shiv bhajan"))
    assert holy[1] - holy[0] > plain[1] - plain[0] + 1


def test_songs_of_different_moods_are_further_apart():
    same, none = np.array([1.0, 0]), np.zeros(2)
    love, party = np.array([0.9, 0.1]), np.array([0.1, 0.9])
    assert join(same, none, love) @ join(same, none, love) > join(same, none, love) @ join(same, none, party) + 0.1
