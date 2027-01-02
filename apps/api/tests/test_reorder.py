from helpers import client, make_project, post


def add_shot(base, scene, number):
    body = {"shot_number": number, "title": f"Shot {number}"}
    return post(f"{base}/scenes/{scene}/shots", body)["id"]


def order(base, scene):
    rows = client.get(f"{base}/scenes/{scene}/shots").json()
    return [(row["id"], row["shot_number"]) for row in rows]


def test_reorder_keeps_the_numbers_and_can_be_reversed():
    base, scene, first, _ = make_project()
    second, third = add_shot(base, scene, 4), add_shot(base, scene, 9)
    url = f"{base}/scenes/{scene}/shots/reorder"
    before = order(base, scene)
    numbers = [number for _, number in before]
    ids = [third, first, second]

    response = client.post(url, json={"shot_ids": ids})

    assert response.status_code == 200
    assert order(base, scene) == list(zip(ids, numbers))
    client.post(url, json={"shot_ids": [shot_id for shot_id, _ in before]})
    assert order(base, scene) == before


def test_reorder_rejects_a_list_that_is_not_the_scene():
    base, scene, first, _ = make_project()
    second = add_shot(base, scene, 2)
    _, _, stranger, _ = make_project()
    url = f"{base}/scenes/{scene}/shots/reorder"
    before = order(base, scene)

    for ids in ([first], [first, first], [first, stranger],
                [first, second, stranger]):
        assert client.post(url, json={"shot_ids": ids}).status_code == 409
    assert client.post(url, json={"shot_ids": []}).status_code == 422
    assert client.post(f"{base}/scenes/missing/shots/reorder",
                       json={"shot_ids": [first]}).status_code == 404
    assert order(base, scene) == before
