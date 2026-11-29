"""Drug of the Day: Glyceryl trinitrate (custom animated scene).

Same script format as the card template; scene.html in this folder is a
bespoke animation keyed to these captions (C(n) = start of caption n).
"""
from core.captions import phrases as S

VOICE = "af_heart"
SPEED = 1.1
PH = {}

LINES = [
    # 0 hook
    [S(("This tablet goes under your tongue,", "This tablet goes *under your tongue,*"), ("not down your throat.", "not down your *throat.*")),
     S(("Here's why.", "Here's *why.*")),
     S(("Glyceryl trinitrate,", "*Glyceryl trinitrate,*"), ("a nitrate vasodilator.", "a nitrate *vasodilator.*"))],
    # 1 mechanism
    [S(("G T N is metabolised", "GTN is metabolised"), ("to nitric oxide.", "to *nitric oxide.*")),
     S(("N O binds guanyl cyclase,", "NO binds *guanyl cyclase,*"), ("which increases c G M P.", "which increases *cGMP.*")),
     S(("The result is vasodilation.", "The result is *vasodilation:*"), ("Smooth muscle relaxes.", "smooth muscle *relaxes.*"))],
    # 2 uses
    [S(("Used in angina.", "Used in *angina.*")),
     S(("Sublingual G T N", "*Sublingual* GTN"), ("aborts an attack fast.", "aborts an attack *fast.*")),
     S(("Long-acting forms", "*Long-acting* forms"), ("prevent attacks.", "*prevent* attacks."))],
    # 3 adverse effects
    [S(("Throbbing headache, flushing,", "Throbbing *headache,* *flushing,*"), ("dizziness,", "*dizziness,*"),
       ("and postural hypotension.", "and *postural hypotension.*")),
     S(("Tolerance", "*Tolerance*"), "with continuous use."),
     S(("Never with sildenafil,", "Never with *sildenafil,*"), ("because it causes severe hypotension.", "because it causes *severe hypotension.*"))],
    # 4 recap
    [S(("Follow pharm daily.", "Follow *@pharm._daily*"))],
]
