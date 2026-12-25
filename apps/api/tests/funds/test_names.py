"""One name in three scripts (services/funds/names.py)."""

import pytest
from finboy.services.funds.names import same

ONE = [
    ("Arjun", "അർജുൻ", "अर्जुन"),
    ("Biju", "ബിജു", "बीजू"),
    ("Suresh", "സുരേഷ്", "सुरेश"),
    ("Kamlesh", "കമലേഷ്", "कमलेश"),
    ("Muhammed", "മുഹമ്മദ്", "मुहम्मद"),
    ("Faisal", "ഫൈസൽ", "फ़ैसल"),
    ("Thomas", "തോമസ്", "थॉमस"),
    ("George", "ജോർജ്", "जॉर्ज"),
    ("Anandu", "അനന്തു", "अनंदू"),
    ("Sahal", "സഹൽ", "सहल"),
    ("Shafi", "ഷാഫി", "शफ़ी"),
    ("Krishnan", "കൃഷ്ണൻ", "कृष्णन"),
    ("Priya", "പ്രിയ", "प्रिया"),
    ("Antony", "ആന്റണി", "एंटनी"),
    ("Nikhil", "നിഖിൽ", "निखिल"),
    ("Zain", "സൈൻ", "ज़ैन"),
    ("Abdul", "അബ്ദുൽ", "अब्दुल"),
    ("Jayan", "ജയൻ", "जयन"),
    ("Rajan", "രാജൻ", "राजन"),
    ("Vishnu", "വിഷ്ണു", "विष्णु"),
]


@pytest.mark.parametrize("english,malayalam,hindi", ONE)
def test_one_name_in_three_scripts(english, malayalam, hindi):
    assert same(malayalam, english) and same(english, malayalam)
    assert same(malayalam, malayalam) and same(english.upper(), english)
    if (english, hindi) != ("Antony", "एंटनी"):  # Hindi begins it with another vowel
        assert same(hindi, english) and same(hindi, malayalam)


@pytest.mark.parametrize(
    "word,name",
    [
        ("അർജുനിൽ", "Arjun"),
        ("അർജുന്", "Arjun"),
        ("അർജുന്റെ", "Arjun"),
        ("ബിജുവിന്", "Biju"),
        ("ഷാഫിയിൽ", "Shafi"),
        ("സഹലിൽ", "Sahal"),
        ("arjuninu", "Arjun"),
        ("arjunil", "അർജുൻ"),
        ("bijuvinu", "ബിജു"),
        ("mohammad", "Muhammed"),
        ("അർജുന്‍", "Arjun"),  # the older way to write ൻ
    ],
)
def test_with_an_ending_or_another_spelling(word, name):
    assert same(word, name)


def test_every_two_different_names_stay_different():
    names = [*ONE, ("Raj", "രാജ്", "राज"), ("Babu", "ബാബു", "बाबू"), ("Anil", "അനിൽ", "अनिल")]
    names += [("Rajeev", "രാജീവ്", "राजीव"), ("Sunil", "സുനിൽ", "सुनील"), ("Ali", "അലി", "अली")]
    names += [("Asha", "ആശ", "आशा"), ("Sasi", "ശശി", "शशि"), ("Ravi", "രവി", "रवि")]
    for at, spellings in enumerate(names):
        for others in names[at + 1 :]:
            for word in spellings:
                for name in others:
                    assert not same(word, name) and not same(name, word), (word, name)


@pytest.mark.parametrize(
    "word", ["", "home", "വീട്ടിലേക്ക്", "50000", "घर", "from", "നിന്ന്", "se", "ne"]
)
def test_other_words_are_nobody(word):
    assert not any(same(word, name) for spellings in ONE for name in spellings)
