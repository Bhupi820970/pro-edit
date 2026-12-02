from pipeline_lib.sourcing import Sourcer


def test_box_clean_clip_trusted():
    e = {"id": "a", "via": "box-fetch", "box_checks": {"overlay": "clean"}}
    r = Sourcer._box_local_vet(e)
    assert r and r["accept"] and r["checked_by"] == "box-local"


def test_unchecked_or_unusable_or_non_box_not_trusted():
    assert Sourcer._box_local_vet({"id": "b", "via": "box-fetch"}) is None
    assert Sourcer._box_local_vet({"id": "c", "via": "box-fetch", "box_checks": {"overlay": "clean"},
                                   "unusable": "audit"}) is None
    assert Sourcer._box_local_vet({"id": "d", "via": "youtube-search",
                                   "box_checks": {"overlay": "clean"}}) is None
