from datetime import date

from backend import memory


def test_read_missing_returns_default():
    assert memory.read("notes", []) == []


def test_append_adds_id_and_date_and_keeps_given_id():
    item = memory.append("notes", {"text": "x"})
    assert len(item["id"]) == 8 and item["date"] == date.today().isoformat()
    assert memory.read("notes", []) == [item]
    assert memory.append("notes", {"id": "n1"})["id"] == "n1"


def test_update_merges_fields():
    item = memory.append("mistakes", {"played": "e4"})
    memory.update("mistakes", item["id"], {"explanation": "why"})
    assert memory.read("mistakes", [])[0] == {**item, "explanation": "why"}


def test_delete_removes_item():
    a = memory.append("notes", {"text": "a"})
    b = memory.append("notes", {"text": "b"})
    memory.delete("notes", a["id"])
    assert memory.read("notes", []) == [b]


def test_everything_has_all_three_keys():
    assert memory.everything() == {"profile": {}, "attempts": [], "notes": []}
