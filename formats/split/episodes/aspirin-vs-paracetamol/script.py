"""Split: Aspirin vs Paracetamol.

Scenes: 0 hook, 1 aspirin patient, 2 paracetamol patient (paused on "why not aspirin?"),
3 aspirin explained, 4 Reye's syndrome, 5 verdict table.
scene.html keys animations to caption positions, e.g. cs(1,3) = scene 1, caption 3.
"""
from core.captions import phrases as S

VOICE = "af_heart"
SPEED = 1.0

PH = {
    "Reye's": "ɹˈaɪz",
    "paracetamol": "pˌæɹəsˈiːtəmɑːl",
    "Paracetamol": "pˌæɹəsˈiːtəmɑːl",
    "acetylcysteine": "əsˌiːtəlsˈɪstiːn",
    "prostaglandins": "pɹˌɑːstəɡlˈændɪnz",
}

LINES = [
    # 0 hook
    [S("Two patients."), S(("Two painkillers.", "Two *painkillers.*"))],
    # 1 aspirin patient
    [S("An adult", "with a swollen knee", ("takes aspirin.", "takes *aspirin.*")),
     S("Pain and swelling", "come down..."),
     S("but now", ("his stomach burns.", "his *stomach burns.*"))],
    # 2 paracetamol patient
    [S("A child with flu", ("gets paracetamol.", "gets *paracetamol.*")),
     S(("The fever drops.", "The *fever* drops.")),
     S("So why not", ("give aspirin instead?", "give *aspirin* instead?"))],
    # 3 why aspirin hurts the stomach
    [S("Aspirin is", ("anti inflammatory", "*anti-inflammatory*"), ("only at high doses,", "only at *high doses,*")),
     S("and it blocks", ("cox one in the stomach.", "*COX-1* in the stomach.")),
     S(("Fewer protective", "Fewer *protective*"), ("prostaglandins", "*prostaglandins*"),
       ("means gastritis", "means *gastritis*"), ("and ulcers.", "and *ulcers.*"))],
    # 4 why not in children
    [S("In a child", "with viral fever,", "aspirin can cause", ("Reye's syndrome,", "*Reye's syndrome,*")),
     S(("damaging the liver", "damaging the *liver*"), ("and brain.", "and *brain.*")),
     S(("Paracetamol", "*Paracetamol*"), "is the safe choice.")],
    # 5 verdict
    [S("Aspirin:", ("anti inflammatory,", "*anti-inflammatory,*"), ("antiplatelet,", "*antiplatelet,*"),
       ("hard on the stomach.", "hard on the *stomach.*")),
     S("Paracetamol:", "gentle, but overdose", ("hits the liver.", "hits the *liver.*")),
     S("Antidote:", ("N acetylcysteine.", "*N-acetylcysteine.*")),
     S("Save this", ("for your exam.", "for your *exam.*"))],
]
