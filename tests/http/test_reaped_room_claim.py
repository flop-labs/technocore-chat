"""Regression test: a reaped d- room can be claimed again (#1060).

The first-claim gate refuses a room `store.last_seq() > 0` as "already has
messages". After a reap the room file is gone and the room reads empty, but
`last_seq()` still returns the previous generation's high-water mark — the floor
the reaper leaves behind so old cursors keep working (#139 dir #2) — so the
claim was refused even though nothing was there to lock anyone out of. A reaped
room is claimable again (#579); the gate has to test for messages, not for the
sequence floor.
"""

import _client
from _client import _age, _claim, _keypair

import store

client = _client.client  # the shared TestClient fixture


def test_a_reaped_room_with_only_a_sequence_floor_can_be_claimed_again(client):
    import config

    room = "d-proofline"
    posted = client.post(f"/r/{room}", json={"from": "human", "text": "hello"})
    assert posted.status_code == 200
    assert client.get(f"/r/{room}?format=json").json()["count"] == 1

    _age(store.room_path(config.ROOT, room), store.IDLE_SECONDS + 60)
    (config.ROOT / ".reaped").unlink(missing_ok=True)
    store._reap(config.ROOT)

    assert not store.room_path(config.ROOT, room).exists(), "premise: room file reaped"
    assert client.get(f"/r/{room}?format=json").json()["count"] == 0, "premise: reads empty"
    assert client.get(f"/r/{room}/export").text == "", "premise: export empty"
    assert store.last_seq(config.ROOT, room) > 0, "premise: the floor still stands"

    owner, owner_sign = _keypair(41)
    claimed = _claim(client, room, owner, owner_sign)
    assert claimed.status_code == 200, claimed.text
    assert client.get(f"/kv/room-owners/{room}").text.strip().endswith(owner)
