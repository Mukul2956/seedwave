from collections import Counter


def test_health(client):
    assert client.get("/health").json()["songs"] == 80


def test_playlist_is_ranked_and_leaves_out_the_seed(client):
    r = client.post("/playlist", json={"seeds": [1000]}).json()
    scores = [t["score"] for t in r["tracks"]]
    assert len(scores) == 10 and scores == sorted(scores, reverse=True)
    assert 1000 not in [t["id"] for t in r["tracks"]]
    assert r["seeds"][0]["id"] == 1000


def test_playlist_caps_each_artist(client):
    tracks = client.post("/playlist", json={"seeds": [1000], "k": 20}).json()["tracks"]
    assert max(Counter(t["lead"] for t in tracks).values()) <= 2


def test_zero_variety_takes_the_closest_song(client):
    plain = client.post("/playlist", json={"seeds": [1000], "diversity": 0}).json()["tracks"]
    varied = client.post("/playlist", json={"seeds": [1000], "diversity": 0.8}).json()["tracks"]
    assert plain[0]["score"] >= varied[-1]["score"]
    assert sum(t["score"] for t in plain) >= sum(t["score"] for t in varied)


def test_unknown_seed_is_listened_to(client):
    r = client.post("/playlist", json={"seeds": [77]}).json()
    assert r["seeds"][0]["in_catalog"] is False
    assert r["seeds"][0]["x"] is not None and len(r["seeds"][0]["peaks"]) == 48
    assert len(r["tracks"]) == 10


def test_journey_runs_between_two_seeds(client):
    tracks = client.post("/playlist", json={"seeds": [1000, 1040], "mode": "journey"}).json()["tracks"]
    ids = [t["id"] for t in tracks]
    assert len(ids) == len(set(ids)) == 10 and not {1000, 1040} & set(ids)


def test_blend_repeats_nothing_and_keeps_artist_limits(client):
    tracks = client.post("/playlist", json={"seeds": [1000, 1001]}).json()["tracks"]
    ids = [t["id"] for t in tracks]
    assert len(ids) == len(set(ids)) == 10 and not {1000, 1001} & set(ids)
    assert max(Counter(t["lead"] for t in tracks).values()) <= 2


def test_vibe(client):
    r = client.post("/vibe", json={"text": "dark cowbell"}).json()
    assert len(r["tracks"]) == 10 and "x" in r


def test_vibe_stays_in_a_named_genre(client):
    tracks = client.post("/vibe", json={"text": "slow jazz", "k": 5}).json()["tracks"]
    assert len(tracks) == 5 and {t["genre"] for t in tracks} == {"jazz"}


def test_search_mixes_catalog_and_apple(client):
    r = client.get("/search", params={"q": "song"}).json()
    assert any(s["in_catalog"] for s in r) and r[-1]["id"] == 77 and not r[-1]["in_catalog"]


def test_search_survives_apple_being_down(client, apple):
    apple.down = True
    assert len(client.get("/search", params={"q": "song"}).json()) == 8


def test_unknown_seed_says_when_apple_is_down(client, apple):
    apple.down = True
    r = client.post("/playlist", json={"seeds": [77]})
    assert r.status_code == 503 and "busy" in r.json()["detail"]


def test_missing_song(client):
    assert client.post("/playlist", json={"seeds": [5]}).status_code == 404
    assert client.get("/preview/5").status_code == 404


def test_preview(client):
    assert client.get("/preview/1003").json() == {"url": "https://p/3"}


def test_bad_input_is_refused(client):
    assert client.post("/playlist", json={"seeds": []}).status_code == 422
    assert client.post("/playlist", json={"seeds": [1000], "diversity": 3}).status_code == 422
