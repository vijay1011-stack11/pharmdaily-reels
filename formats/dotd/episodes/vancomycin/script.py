"""Drug of the Day: Vancomycin (custom animated scene, hook-style).

Opens on red man syndrome and a "guess the drug" ring, then reveals the drug.
Faster voice and tighter gaps than the card template, set below.
Reviewer flags (C. diff first choice, VRE mechanism, AUC-guided monitoring) are
in the project notes; the reel avoids ranking C. diff treatments.
"""
from core.captions import phrases as S

VOICE = "af_heart"
SPEED = 1.22

# Pacing overrides (defaults in formats/dotd/build.py)
LEAD = 0.10
SENT_GAP = 0.14
TAIL = 0.18
END_HOLD = 1.6

PH = {
    "glycopeptide": "ɡlˌaɪkoʊpˈɛptaɪd",
    "alanyl": "ˈæləˌnɪl",
    "alanine": "ˈæləˌniːn",
    "peptidoglycan": "pˌɛptɪdoʊɡlˈaɪkæn",
    "enterococcal": "ˌɛntəɹoʊkˈɑːkəl",
    "gentamicin": "dʒˌɛntəmˈaɪsɪn",
    "difficile": "dˌɪfɪsˈiːl",
    "aminoglycosides": "ɐmˌiːnoʊɡlˈaɪkəsaɪdz",
}

LINES = [
    # 0 hook
    [S("Flushing, chills,", ("a red rash,", "a *red rash,*"), ("after a fast IV drip.", "after a *fast IV drip.*")),
     S(("That's red man syndrome.", "That's *red man syndrome.*")),
     S(("Guess the drug.", "Guess the *drug.*"))],
    # 1 reveal
    [S(("It's Vancomycin,", "It's *Vancomycin,*"), ("a glycopeptide antibiotic.", "a *glycopeptide* antibiotic.")),
     S("Save this reel", ("for your exam.", "for your *exam.*"))],
    # 2 mechanism
    [S("It binds", ("D alanyl D alanine", "*D-alanyl-D-alanine*"), "on peptidoglycan,", "blocking",
       ("cell wall assembly", "*cell wall* assembly"), ("and cross-linking.", "and *cross-linking.*"))],
    # 3 uses
    [S(("Serious MRSA infections,", "Serious *MRSA* infections,")),
     S(("penicillin-resistant pneumococcus,", "penicillin-resistant *pneumococcus,*")),
     S(("enterococcal endocarditis,", "*enterococcal endocarditis,*"), ("with gentamicin.", "with *gentamicin.*")),
     S(("Surgical prophylaxis,", "*Surgical prophylaxis,*"), ("in penicillin allergy", "in *penicillin allergy*"),
       ("or high MRSA settings.", "or high *MRSA* settings.")),
     S("And orally,", ("for C difficile colitis.", "for *C. difficile* colitis."))],
    # 4 adverse effects
    [S(("Rash, urticaria,", "*Rash, urticaria,*"), ("abdominal pain,", "*abdominal pain,*")),
     S(("diarrhoea,", "*diarrhoea,*"), ("and C difficile colitis.", "and *C. difficile* colitis.")),
     S(("Ototoxicity", "*Ototoxicity*"), ("and nephrotoxicity,", "and *nephrotoxicity,*"),
       ("worse with aminoglycosides.", "worse with *aminoglycosides.*")),
     S(("Red man syndrome,", "*Red man syndrome,*"), ("thrombophlebitis,", "*thrombophlebitis,*"),
       ("and rarely, liver damage.", "and rarely, *liver damage.*"))],
    # 5 outro
    [S("Guessed it?", ("Follow pharm daily.", "Follow *@pharm._daily*"))],
]
