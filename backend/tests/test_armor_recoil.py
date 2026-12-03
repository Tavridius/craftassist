import pytest

from app.db.index import GameDB


def numeric(key, name, value):
    return {"type": "numeric", "name": {"key": key, "lines": {"ru": name}}, "value": value}


RECOIL = "stalker.artefact_properties.factor.recoil_bonus"


@pytest.mark.parametrize("item_id", ["g43k0", "zzjk2", "other"])
@pytest.mark.parametrize("native", [None, -15, -12, 0])
@pytest.mark.parametrize("ptn", [0, 15])
def test_armor_recoil(item_id, native, ptn, monkeypatch):
    db = GameDB()
    elements = [numeric("core.tooltip.info.weight", "Вес", 20)]
    if native is not None:
        elements.append(numeric(RECOIL, "Отдача", native))
    doc = {"infoBlocks": [{"elements": elements}]}
    monkeypatch.setattr(db, "_item_json", lambda _: doc)
    monkeypatch.setattr(db, "_variant_json", lambda *_: doc)
    rows = db.characteristics(item_id, ptn)
    recoil = [(r["key"], r["value"], r["num"], r["unit"]) for r in rows if "recoil" in r["key"]]
    expected = -15 if native is None and item_id != "other" else native
    assert recoil == ([] if expected is None else [(RECOIL, str(expected), expected, "%")])


def test_variant_recoil_overrides_legacy_fallback(monkeypatch):
    db = GameDB()
    base = {"infoBlocks": [{"elements": [numeric("core.tooltip.info.weight", "Вес", 20)]}]}
    variant = {"infoBlocks": [{"elements": [numeric(RECOIL, "Отдача", -12)]}]}
    monkeypatch.setattr(db, "_item_json", lambda _: base)
    monkeypatch.setattr(db, "_variant_json", lambda *_: variant)
    rows = db.characteristics("g43k0", 15)
    assert [(r["num"], r["unit"]) for r in rows if "recoil" in r["key"]] == [(-12, "%")]
