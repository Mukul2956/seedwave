import pytest

from app import main

KINDS = [
    ("/playlist", {"seeds": [1000]}),
    ("/playlist", {"seeds": [1022, 1000]}),
    ("/playlist", {"seeds": [1022, 1000], "mode": "journey"}),
    ("/vibe", {"text": "dark cowbell"}),
]


def ask(client, path, body, **thumbs):
    return client.post(path, json=body | thumbs).json()["tracks"]


def ids(tracks):
    return [t["id"] for t in tracks]


@pytest.mark.parametrize("path, body", KINDS)
def test_thumbs_down_replaces_only_that_song(client, path, body):
    before = ask(client, path, body)
    gone = before[3]["id"]
    keep = [None if i == gone else i for i in ids(before)]
    after = ask(client, path, body, disliked=[gone], keep=keep)
    assert [a == b for a, b in zip(ids(before), ids(after))] == [at != 3 for at in range(10)]
    assert len(set(ids(after))) == 10
    for a, b in zip(before, after):
        assert a["id"] != b["id"] or a["score"] == pytest.approx(b["score"], abs=1e-5)


@pytest.mark.parametrize("path, body", KINDS)
def test_thumbs_up_keeps_the_song_and_brings_others_like_it(client, path, body):
    before = ask(client, path, body)
    loved = before[4]["id"]
    after = ask(client, path, body, liked=[loved], keep=[i if i == loved else None for i in ids(before)])
    assert after[4]["id"] == loved and len(set(ids(after))) == 10
    store, column = main.state.store, "clap" if path == "/vibe" else "sound"

    def closeness(tracks):
        return sum(store.vector(column, i) @ store.vector(column, loved) for i in ids(tracks) if i != loved)

    assert closeness(after) > closeness(before)


@pytest.mark.parametrize("path, body", KINDS)
def test_thumbs_are_remembered_when_the_list_is_rebuilt(client, path, body):
    before = ids(ask(client, path, body))
    up, down = before[1], before[0]
    after = ids(ask(client, path, body | {"diversity": 0.8}, liked=[up], disliked=[down], keep=[None, up] + [None] * 8))
    assert after[1] == up and down not in after
    placed = ids(ask(client, path, body, liked=[up], disliked=[down]))  # no places given
    assert up in placed and down not in placed


def test_a_replacement_stays_in_its_half_of_a_blend(client):
    body = {"seeds": [1022, 1000]}
    before = ids(ask(client, "/playlist", body))
    for at, language in ((0, "hi"), (1, "en")):
        keep = [None if i == at else x for i, x in enumerate(before)]
        assert ask(client, "/playlist", body, disliked=[before[at]], keep=keep)[at]["language"] == language


def test_a_liked_song_must_fit_the_language(client):
    tracks = ask(client, "/playlist", {"seeds": [1022]}, liked=[1001])  # English, liked while any language was allowed
    assert {t["language"] for t in tracks} == {"hi"}


def test_a_full_list_comes_back_as_it_was(client):
    """This is how a copied link shows the same songs."""
    some = [1030, 1031, 1035, 1036, 1040, 1041, 1025, 1026, 1042, 1037]
    assert ids(ask(client, "/playlist", {"seeds": [1022]}, liked=[1035], keep=some)) == some


def test_odd_thumbs_do_no_harm(client):
    """Unknown songs, the seed itself, repeats, and a song both liked and disliked."""
    tracks = ask(client, "/playlist", {"seeds": [1000]}, liked=[5, 1000, 1002], disliked=[6, 1002],
                 keep=[5, 1000, 1002, 1003, 1003, None])
    assert len(set(ids(tracks))) == 10 and not {5, 6, 1000, 1002} & set(ids(tracks)) and tracks[3]["id"] == 1003


def test_a_short_language_still_fills_up(client):
    before = ids(ask(client, "/playlist", {"seeds": [1079]}))
    after = ids(ask(client, "/playlist", {"seeds": [1079]}, disliked=[before[5]],
                    keep=[None if i == 5 else x for i, x in enumerate(before)]))
    assert len(set(after)) == 10 and sum(a != b for a, b in zip(before, after)) == 1
