import numpy as np

from app.ranking import rerank, slerp, title_key, unit
from app.vibe import find_genres


def cand(i, title, artist, score):
    return dict(id=i, title=title, lead=artist, artist=artist, score=score)


def test_versions_of_a_song_share_a_key():
    assert title_key("FATALITY (Slowed) [feat. X]") == title_key("Fatality")


def test_titles_in_other_scripts_keep_their_key():
    assert title_key("夜に駆ける") != title_key("群青")
    assert title_key("(G)I-DLE") != ""


def test_other_versions_of_the_seed_are_dropped():
    vecs = unit(np.random.default_rng(0).normal(size=(2, 4)))
    out = rerank([cand(1, "Fatality (Slowed)", "a", .9), cand(2, "Other", "b", .8)], vecs, 5, 0,
                 [dict(id=9, title="FATALITY")])
    assert [c["id"] for c in out] == [2]


def test_one_artist_cannot_crowd_out_the_rest():
    cands = [cand(i, f"a{i}", "a", 1 - i / 100) for i in range(60)] + [cand(99, "b", "b", .1)]
    out = rerank(cands, unit(np.random.default_rng(0).normal(size=(61, 4))), 10, 0.3, [])
    assert [c["lead"] for c in out] == ["a", "a", "b"]


def test_empty_pool():
    assert rerank([], np.zeros((0, 4)), 10, 0.3, []) == []


def test_slerp_keeps_unit_length_and_hits_both_ends():
    a, b = unit(np.array([1.0, 0])), unit(np.array([0, 1.0]))
    assert np.allclose(slerp(a, b, 0), a) and np.allclose(slerp(a, b, 1), b)
    assert np.isclose(np.linalg.norm(slerp(a, b, 0.4)), 1)


def test_genre_names_are_found_whole_and_longest_first():
    names = {"hip hop": "hiphop", "desi hip hop": "desihiphop", "phonk": "phonk", "rap": "hiphop", "r&b": "rnb"}
    assert find_genres("dark drift PHONK, heavy cowbell", names) == ["phonk"]
    assert find_genres("desi hip-hop", names) == ["desihiphop"]
    assert find_genres("a trapeze wrapped in paper", names) == []
    assert find_genres("slow r&b", names) == ["rnb"]
