from pipeline_lib.titles import done_topics, stock_source_ids, topic_key
import box_fetch as B


def test_scenes_of_one_title_share_topic():
    a = topic_key("Better Call Saul - Lalo Tails Mike (S4E10) | Movieclips", "series")
    b = topic_key("Better Call Saul - Saul and Kim Con a Client (S5E1) | Movieclips", "series")
    assert a == b == "better call saul"


def test_gta_and_talk_shows_exempt():
    assert topic_key("GTA Online: The Chop Shop Now Available", "gta") == ""
    assert topic_key("Ryan Gosling Plays Box of Lies | The Tonight Show", "celebrity") == ""


def test_done_topics_skip_failed_and_dead_ids():
    st = {"videos": [
        {"state": "ready", "category": "anime", "sources": [{"id": "aaaaaaaaaaa", "title": "Moana 2 | Call to Motufetu - Deleted Scene"}]},
        {"state": "qa_failed", "category": "movie", "sources": [{"id": "bbbbbbbbbbb", "title": "GOAT (2026) 4K - Rap (9/12) | Movieclips"}]},
    ]}
    done = done_topics([st])
    assert "moana 2" in done and "goat" not in done
    assert stock_source_ids([st]) == {"aaaaaaaaaaa"}
    man = {"clips": [{"id": "aaaaaaaaaaa", "title": "Moana 2 | Call to Motufetu", "category": "anime"},
                     {"id": "ccccccccccc", "title": "Moana 2 - You're Welcome Scene", "category": "anime"},
                     {"id": "ddddddddddd", "title": "Spirited Away - Train Scene", "category": "anime"}]}
    assert B.topic_dead_ids(man, done, stock_source_ids([st])) == {"ccccccccccc"}
