"""Whether two spellings are one name: "Arjun", "arjuninu", "അർജുൻ" and "अर्जुन".

The person abroad often types their name in English letters, and the family says or writes it in
Malayalam or Hindi. Each spelling becomes the sounds it is made of, coarse enough to survive how
people write names (t and d, sh and s, e and i, o and u count as one; a short "a" isn't written)
and exact enough to keep Raj from Rajan. Nothing here is a list of names, and nothing is stored.
"""

import re
import unicodedata

_LATIN = {
    **dict.fromkeys(("chh", "ch"), "C"),
    **dict.fromkeys(("th", "dh", "t", "d"), "T"),
    **dict.fromkeys(("kh", "ck", "k", "c", "q"), "k"),
    **dict.fromkeys(("gh", "g"), "g"),
    **dict.fromkeys(("jh", "j"), "j"),
    **dict.fromkeys(("ph", "f"), "f"),
    **dict.fromkeys(("bh", "b"), "b"),
    **dict.fromkeys(("sh", "s", "x", "z"), "s"),
    **dict.fromkeys(("zh", "l"), "l"),
    **dict.fromkeys(("v", "w"), "v"),
    **{letter: letter for letter in "hmnpr"},
}
_LATIN_VOWELS = {"a": "a", "e": "i", "i": "i", "y": "i", "o": "u", "u": "u"}
# Devanagari's letters by sound. Malayalam's block has the same letters 0x400 further on.
_INDIC = {
    "k": "कख",
    "g": "गघ",
    "C": "चछ",
    "j": "जझ",
    "T": "टठडढतथदध",
    "n": "नणङञ",
    "p": "प",
    "f": "फ",
    "b": "बभ",
    "m": "म",
    "r": "रऱ",
    "l": "लळऴ",
    "v": "व",
    "s": "सशष",
    "h": "ह",
}
_SIGNS = {"a": "अआा", "i": "इईऍऎएऐिीॅॆेैय", "u": "उऊऑऒओऔुूॉॊोौ"}
_MALAYALAM = 0x400


def _both(letters: str) -> str:
    return letters + "".join(chr(ord(letter) + _MALAYALAM) for letter in letters)


_CONSONANTS = {letter: sound for sound, letters in _INDIC.items() for letter in _both(letters)}
# Malayalam's chillus and both scripts' nasal signs.
_CONSONANTS |= {"ൺ": "n", "ൻ": "n", "ർ": "r", "ൽ": "l", "ൾ": "l", "ൿ": "k"}
_CONSONANTS |= {"\u0d02": "m", "\u0902": "n", "\u0901": "n"}
_VOWELS = {letter: sound for sound, letters in _SIGNS.items() for letter in _both(letters)}
_VOWELS["\u0d57"] = "u"
_VIRAMA = {"\u094d", "\u0d4d"}
_WITH_R = frozenset(_both("ृऋ"))  # a vowel spoken "ri", as in Krishna

# What Malayalam adds to a name: to, from, of and with ("അർജുനിൽ നിന്ന്", "bijuvinu").
_ENDINGS = re.compile(
    r"(?:(?:വ|യ)?(?:ിൽ|ിന്|ിനു|ിന്റെ|ിനോട്|ിനെ)|യ്ക്ക്|ക്ക്|യ്ക്കു|ക്കു|യുടെ|ുടെ|യോട്|ോട്|്റെ|െ"
    r"|[vy]?(?:il|inu|inte|inod|inodu|ine)|(?:y?kk?u?)|yude|ude|yod|yodu|nte)$"
)
_SOFT_G = re.compile(r"g(?=[ei])")
_LONGEST = 24


def same(word: str, name: str) -> bool:
    """Whether `word` is `name`, in any of the three scripts, with or without an ending."""
    word, name = _plain(word), _plain(name)
    if not word or not name or len(word) > _LONGEST:
        return False
    if word == name:
        return True
    wanted = _keys(name)
    return any(_alike(key, other) for key in _heard(word) for other in wanted)


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFC", text.casefold())
    return text.replace("\u200c", "").replace("\u200d", "").strip(" .,!।'’")


def _heard(word: str) -> set[str]:
    """The word's sounds, and its sounds without an ending."""
    found = _ENDINGS.search(word)
    bare = word[: found.start()] if found and found.start() >= 2 else ""
    return _keys(word) | (_keys(bare) if bare else set())


def _keys(word: str) -> set[str]:
    """One key, or two when a "g" may be the one in George."""
    return {key for spelling in (word, _SOFT_G.sub("j", word)) if (key := _key(spelling))}


def _key(word: str) -> str:
    """The sounds in order. Vowels between two consonants become one, "a" is left out except at
    the start, and a doubled consonant counts once."""
    # Malayalam writes a double t and "nt" with the letter for r.
    word = word.replace("റ്റ", "ട").replace("ന്റ", "ന്ട").replace("ൻറ", "ന്ട").replace("ज़", "z")
    sounds: list[str] = []
    vowels = ""  # since the last consonant
    at = 0
    while at < len(word):
        letter = word[at]
        for size in (3, 2, 1):
            if (sound := _LATIN.get(word[at : at + size])) is not None:
                at += size - 1
                break
        else:
            sound = _CONSONANTS.get(letter)
        if letter in _WITH_R:
            sound = "r"
        if sound is not None:
            _close(sounds, vowels)
            if vowels or not sounds or sounds[-1] != sound:
                sounds.append(sound)
            vowels = "i" if letter in _WITH_R else ""
            # An Indian letter carries its own "a" unless a sign or a virama follows.
            follows = word[at + 1 : at + 2]
            if letter in _CONSONANTS and follows not in _VIRAMA and follows not in _VOWELS:
                vowels += "a"
        elif (vowel := _LATIN_VOWELS.get(letter) or _VOWELS.get(letter)) is not None:
            vowels += vowel
        elif letter not in _VIRAMA and unicodedata.category(letter)[0] != "M":
            return ""  # not a name's letter
        at += 1
    _close(sounds, vowels)
    if sounds and sounds[-1] == "h":
        sounds.pop()
    return "".join(sounds)


def _close(sounds: list[str], vowels: str) -> None:
    kind = "u" if "u" in vowels else "i" if "i" in vowels else "a" if vowels else ""
    if kind and (kind != "a" or not sounds):
        sounds.append(kind)


def _alike(one: str, two: str) -> bool:
    """The same consonants in order, and the same vowels. One vowel may differ in a name of three
    or more consonants: Muhammed and മുഹമ്മദ്."""
    if one == two:
        return True
    bones = [sound for sound in one if sound not in "aiu"]
    if len(bones) < 3 or bones != [sound for sound in two if sound not in "aiu"]:
        return False
    if (one[0] in "aiu" or two[0] in "aiu") and one[0] != two[0]:
        return False
    first, second = ([sound for sound in key if sound in "iu"] for key in (one, two))
    if len(first) > len(second):
        first, second = second, first
    if len(first) == len(second):
        return sum(a != b for a, b in zip(first, second, strict=True)) <= 1
    return len(second) - len(first) == 1 and any(
        second[:at] + second[at + 1 :] == first for at in range(len(second))
    )
