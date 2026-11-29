import re

from voice_performance import split_take


def phrases(text, **extra):
    scene = {"voice": text, "spokenText": text, "voiceEngine": "piper", "voiceTone": "energetic"} | extra
    return [(chunk["voice"], pause) for chunk, pause in split_take(scene)]


def test_emphasis_at_sentence_end_never_yields_punctuation_only_chunk():
    out = phrases("Halatlar [[koptu]]. Kabin [[düşüyor]]. Ve iki çene rayı sıkıştırır. [[Paraşüt fren]]!")
    assert out and all(re.search(r"\w", text) for text, _ in out), out
    assert [t for t, _ in out] == ["Halatlar", "koptu", "Kabin", "düşüyor", "Ve iki çene rayı sıkıştırır.", "Paraşüt fren"]


def test_sentence_end_pause_lands_on_emphasised_last_word():
    out = dict(phrases("Halatlar [[koptu]]. Sonra.", pauseMs=300))
    assert out["koptu"] == 300 and out["Halatlar"] == 0


def test_question_rises_even_when_it_ends_with_emphasis():
    scene = {"voice": "", "spokenText": "Ya fren de [[yetmezse]]?", "voiceEngine": "piper", "voiceTone": "energetic", "pitch": 1.0}
    chunks = split_take(scene)
    assert chunks[-1][0]["voice"] == "yetmezse" and chunks[-1][0]["pitch"] > 1.0
