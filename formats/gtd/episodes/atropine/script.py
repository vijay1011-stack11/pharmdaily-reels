"""Guess the Drug, Ep 1 (easy): Atropine.

SEGMENTS = (id, sentences, pause after the segment in seconds).
Clue cards, answer letters and chips live in scene.html.
"""
VOICE = "af_heart"
SPEED = 1.05

PH = {
    "Atropine": "ˈætɹəpiːn",
    "muscarinic": "mˌʌskəɹˈɪnɪk",
    "organophosphate": "ɔːɹɡˌænoʊfˈɑːsfeɪt",
    "belladonna": "bˌɛlədˈɑːnə",
    "pharmdaily": "fˈɑːɹm dˈeɪli",
}

SEGMENTS = [
    ("hook", ["Guess the drug before the last clue.", "Most students can't."], 0.35),
    ("c1", ["Clue one.", "It blocks muscarinic receptors."], 1.4),
    ("c2", ["Clue two.", "Dry mouth, blurred vision, and a racing heart."], 1.4),
    ("c3", ["Clue three.", "It's the first drug you give in organophosphate poisoning."], 1.1),
    ("cd", ["Locked in?", "Three.", "Two.", "One."], 0.35),
    ("rev", ["Atropine.", "Made from the belladonna plant.",
             ("It was also used before anesthesia, to dry up saliva.",
              "It was also used before anaesthesia, to dry up saliva.")], 0.5),
    ("cta", ["Which clue did you get it on?", ("Comment one, two, or three.", "Comment 1, 2, or 3."),
             ("Follow pharmdaily.", "Follow @pharm._daily")], 1.2),
]
