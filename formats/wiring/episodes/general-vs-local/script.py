"""Wiring: General vs local anaesthesia ("body = house, brain = main switch").

Scenes: 0 dentist hook, 1 body as a house, 2 general = main switch off,
3 local = one wire cut, 4 who gets which, 5 the LA "train" (aromatic + link + amine),
6 the two-i's trick, 7 save + follow.
"""
VOICE = "am_fenrir"
SPEED = 1.0
PH = {}

LINES = [
    (0, "Why can a dentist pull your tooth while you're wide awake?"),
    (1, "Picture your body as a house."),
    (1, "Your brain is the main switch."),
    (2, "General anaesthesia flips it off."),
    (2, "Whole house dark, unconscious,"),
    (2, "and your breathing and heart need watching."),
    (3, "Local anaesthesia cuts just one wire,"),
    (3, "it blocks sodium entry into the nerve."),
    (3, "One room goes numb. You stay awake."),
    (4, "Major surgery? General."),
    (4, "Minor surgery, or a frail patient? Local, safer."),
    (5, "Every local anaesthetic has the same build:"),
    (5, "a lipophilic aromatic head,"),
    (5, "a hydrophilic amine tail,"),
    (5, "joined by an ester or amide link."),
    (6, "Easy trick: amides have [two eyes,|two i's]"),
    (6, "lidocaine."),
    (6, "Esters have one, procaine."),
    (7, "Save this, and follow [pharm daily.|@pharm._daily]"),
]
