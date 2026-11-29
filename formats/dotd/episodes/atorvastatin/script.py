"""Drug of the Day: Atorvastatin (card template).

LINES = scenes -> sentences -> caption chunks.
A chunk is "text" (spoken and shown as-is) or ("spoken", "*shown*"),
where *word* is shown in teal.
"""
from core.captions import phrases as S

VOICE = "af_heart"
SPEED = 1.0

# Pronunciation fixes: word -> IPA
PH = {
    "Atorvastatin": "ətˌɔːɹvəstˈætɪn",
    "HMGCoA": "ˈeɪtʃ ˈɛm dʒˈiː kˌoʊˈeɪ",
    "rhabdomyolysis": "ɹˌæbdoʊmaɪˈɑːləsɪs",
    "gemfibrozil": "dʒɛmfˈaɪbɹəzɪl",
}

LINES = [
    # 0 intro
    [S("First-choice drug", ("for high LDL cholesterol?", "for high *LDL cholesterol?*")),
     S(("Meet Atorvastatin,", "Meet *Atorvastatin,*"), ("a high-efficacy statin.", "a high-efficacy *statin.*")),
     S("Save this reel", ("for your exam.", "for your *exam.*"))],
    # 1 mechanism
    [S(("It inhibits HMGCoA reductase,", "It inhibits *HMG-CoA reductase,*"), "cutting liver cholesterol synthesis."),
     S(("LDL receptors rise,", "*LDL receptors* rise,"), "clearing more LDL from the blood."),
     S(("LDL falls by up to fifty five percent.", "LDL falls by up to *55%.*"))],
    # 2 uses
    [S(("Uses: raised LDL", "Uses: *raised LDL*"), "and total cholesterol,",
       ("and secondary prevention after M I.", "and *secondary prevention* after MI."))],
    # 3 adverse effects
    [S(("Commonest: muscle aches.", "Commonest: *muscle aches.*")),
     S(("Rarely, rhabdomyolysis.", "Rarely, *rhabdomyolysis.*")),
     S(("Monitor liver enzymes.", "Monitor *liver enzymes.*")),
     S(("Avoid with gemfibrozil.", "Avoid with *gemfibrozil.*")),
     S("Should not be used", ("during pregnancy or lactation.", "during *pregnancy* or *lactation.*"))],
    # 4 recap
    [S(("Follow pharm daily.", "Follow *@pharm._daily*"))],
]
