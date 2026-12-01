"""Q&A Quiz: "Can you get 3/3?" (pregnancy antibiotics, ACE inhibitor, COX-2).

Each question scene: question -> COUNTDOWN -> reveal "C, <drug>." -> explanation.
Options and chips live in scene.html.
"""
from core.captions import phrases as S
from formats.qa.build import COUNTDOWN

VOICE = "af_heart"
SPEED = 1.1

PH = {
    "ACE": "ˈeɪ sˈiː ˈiː",
    "celecoxib": "sɛləkˈɑːksɪb",
    "enalapril": "ɛnˈæləpɹɪl",
    "tetracycline": "tˌɛtɹəsˈaɪkliːn",
}

LINES = [
    # 0 hook
    [S("Can you get", ("all three?", "all *three?*"))],
    # 1 question 1
    [S("Which antibiotic is", ("unsafe in pregnancy?", "*unsafe* in pregnancy?")), COUNTDOWN,
     S(("C, tetracycline.", "*C. Tetracycline*")),
     S(("It stains teeth permanently,", "Stains *teeth* permanently,"), ("and slows bone growth.", "slows *bone growth.*"))],
    # 2 question 2
    [S("Which drug is", ("contraindicated", "*contraindicated*"), "in pregnancy?"), COUNTDOWN,
     S(("C, enalapril.", "*C. Enalapril*")),
     S(("ACE inhibitors", "*ACE inhibitors*"), "damage fetal kidneys,", ("and can cause fetal death.", "can cause *fetal death.*"))],
    # 3 question 3
    [S(("Which is a selective", "Which is a *selective*"), ("cox two inhibitor?", "*COX-2* inhibitor?")), COUNTDOWN,
     S(("C, celecoxib.", "*C. Celecoxib*")),
     S(("Fewer stomach side effects,", "Fewer *GI* side effects,"), ("but more heart attacks and strokes.", "but *↑ MI & stroke* risk."))],
    # 4 end card
    [S(("Comment P D F for more questions,", "Comment *“PDF”* for more"), ("and follow pharm daily.", "Follow *@pharm._daily*"))],
]
