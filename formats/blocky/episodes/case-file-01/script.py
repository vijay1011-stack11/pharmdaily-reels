"""Case File #01: Ravi, 55, crushing chest pain. Which drug do you give first?

A Blocky spin-off: detective office -> patient collapses on the street ->
MCQ with a silent 3-2-1 timer -> "State your answer below" CTA.
The answer is left for the comments; it is not revealed in the reel.

Scenes: 0 title, 1 case file close-up, 2 patient on the street, 3 the question,
4 options A-D, 5 "state your answer", 6 website + follow.
"""
VOICE = "am_michael"
SPEED = 0.9
PH = {}

# Pacing (overrides formats/blocky/build.py defaults)
START = 0.35
SENT_GAP = 0.22
SCENE_GAP = 0.45
SCENE_GAPS = {4: 2.6}     # silent thinking time after the options, while the timer counts down
CUT_LEAD = 0.08
END_HOLD = 1.8

LINES = [
    (0, "In this world, every case starts with a file."),
    (1, "Ravi. [Fifty five.|55]"),
    (2, "Crushing chest pain, for twenty minutes."),
    (3, "Heart attack. Which drug do you give first?"),
    (4, "A, paracetamol."),
    (4, "B, aspirin."),
    (4, "C, warfarin."),
    (4, "D, ibuprofen."),
    (5, "State your answer below."),
    (6, "For more scenario based [M C Qs,|MCQs] visit our website."),
]
