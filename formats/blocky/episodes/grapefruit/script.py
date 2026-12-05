"""Blocky 3D: "Never take these pills with grapefruit juice".

Scenes: 0 town, 1 kitchen (juice turns to poison), 2 gut tunnel (grapefruit knocks out
the CYP3A4 worker), 3 bloodstream (drug level into danger), 4 kitchen close-up (x2),
5 danger-list stage (simvastatin / felodipine / cyclosporine), 6 gut again (day 1-3,
still blocked), 7 town CTA.
"""
VOICE = "am_fenrir"
SPEED = 1.0
PH = {}

LINES = [
    (0, "In this town, everyone starts the day with grapefruit juice."),
    (1, "But that morning juice could turn your medicine into poison."),
    (2, "Grapefruit blocks [C Y P 3A4,|CYP3A4] the gut enzyme that breaks down many drugs."),
    (3, "Less breakdown means more drug in your blood."),
    (4, "It's like a double dose, without taking one."),
    (5, "Watch out with simvastatin: muscle damage."),
    (5, "Felodipine: [low B P.|low BP]"),
    (5, "And cyclosporine: toxicity."),
    (6, "The effect can last up to three days,"),
    (6, "so spacing the juice and the dose [doesn't|doesn't] fix it."),
    (7, "Did you know this? Comment yes or no,"),
    (7, "and follow [pharm daily.|@pharm._daily]"),
]
