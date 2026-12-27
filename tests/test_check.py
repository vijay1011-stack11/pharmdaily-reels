import pytest

from conftest import ROOT
from core.captions import parse_words
from core.script import phrase_problems, sentence, word_problems
from reels import check, cli

EPISODES = sorted(p.parent for p in (ROOT / "formats").glob("*/episodes/*/script.yaml"))

SCRIPT = """\
voice: af_heart
lines:
  - - "Two patients. / [Two painkillers.|Two *painkillers.*]"
cover: {t: 1, hide: [cap]}
"""
SCENE = '<div id="cap"></div><script>window.render=function(t){}</script>'


@pytest.fixture
def episode(tmp_path):
    def make(script=SCRIPT, scene=SCENE):
        (tmp_path / "script.yaml").write_text(script, encoding="utf-8")
        (tmp_path / "scene.html").write_text(scene, encoding="utf-8")
        return tmp_path
    return make


# --- [spoken|display] syntax ----------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Two patients.",
    "COUNTDOWN",
    "Which antibiotic is / [unsafe in pregnancy?|*unsafe* in pregnancy?]",
    "[a|b] / [c|d]",
    "and/or is one word",
])
def test_phrase_syntax_ok(text):
    assert phrase_problems(text) == []


@pytest.mark.parametrize("text, message", [
    ("Which is / [unsafe|*unsafe*", "malformed"),
    ("Which is / unsafe|*unsafe*]", "malformed"),
    ("Which is / [unsafe]", "malformed"),
    ("Which is / [a|b|c]", "malformed"),
    ("Which is / [|shown]", "malformed"),
    ("Which is / [ |shown]", "empty side"),
    ("Which is [unsafe|*unsafe*]", "whole chunk"),
    ("[unsafe|*unsafe*].", "malformed"),
    ("a /  / b", "empty chunk"),
    ("", "empty chunk"),
    ("a /b", "separated by"),
    ("a/ b", "separated by"),
])
def test_phrase_syntax_problems(text, message):
    assert message in " ".join(phrase_problems(text))


@pytest.mark.parametrize("line", ["Plain words only.", "amides have [two eyes,|two i's]", "[a b|c] then [d|e]"])
def test_word_syntax_ok(line):
    assert word_problems(line) == []


@pytest.mark.parametrize("line", [
    "amides have [two eyes,|two i's",
    "amides have [two eyes]",
    "amides have two|too",
    "amides have[two eyes,|two i's]",      # glued to a word: read as plain text
    "amides have [two eyes|two i's], ok",  # the comma would become its own caption
    "  ",
])
def test_word_syntax_problems(line):
    assert word_problems(line)


def test_text_that_passes_is_parsed_without_leftover_brackets():
    for spoken, shown in sentence("a / [b c|*d*]") + parse_words("a [b c|*d*] e"):
        assert not set("[]|") & set(spoken + shown)


# --- script shapes --------------------------------------------------------------------

def test_unquoted_custom_chunk_in_yaml_is_reported():
    """- [C, a|b] without quotes is a YAML list, not a sentence."""
    assert "missing quotes?" in check.line_problems([["Which?", ["C", "a|b"]]])[0]


def test_chunk_lists_from_script_py_are_fine():
    assert check.line_problems([[[("a", "a"), ("b", "*b*")]]]) == []


def test_problem_says_where_it_is():
    assert check.line_problems([["ok"], ["ok", "[bad"]])[0].startswith("scene 1, sentence 1:")
    assert check.line_problems([[0, "ok"], [1, "[bad"]])[0].startswith("lines, item 1:")


@pytest.mark.parametrize("lines", ["text", ["text"], [[]], [[0]], [[0, "a", "b"]]])
def test_wrong_line_shapes(lines):
    assert check.line_problems(lines)


def test_segments():
    assert check.segment_problems([["hook", ["Guess.", ["one two", "1 2"]], 0.3]]) == []


@pytest.mark.parametrize("seg, message", [
    (["hook", ["a"]], "expected [id"),
    (["hook", ["[a|b]"], 0.3], "does not work in segments"),
    (["hook", [["one two", "12"]], 0.3], "same word count"),
    (["hook", [["a", "b", "c"]], 0.3], "expected text"),
    (["hook", [""], 0.3], "empty sentence"),
])
def test_segment_problems(seg, message):
    assert message in check.segment_problems([seg])[0]


# --- scene ----------------------------------------------------------------------------

@pytest.mark.parametrize("html", [
    "<script>window.render=render;</script>",
    "<script>window.renderAt = function(t){}</script>",
    "<script>\nfunction render(t){}\n</script>",
    "<script type='module'>window.renderAt=t=>{}</script>",
])
def test_scene_with_render(html):
    assert check.Scene(html).has_render


@pytest.mark.parametrize("html", [
    "<p>window.render=1</p>",
    "<!-- <script>window.render=render</script> -->",
    "<script>\n  // window.render=render\n</script>",
    "<script>if(window.render==null){}</script>",
    "<script>window.renderer=1</script>",
    "<script type='module'>\nfunction render(t){}\n</script>",   # module scope, not global
])
def test_scene_without_render(html):
    assert not check.Scene(html).has_render


def test_scene_ids_from_html_and_javascript():
    html = """<div id="cap"></div><!-- <i id="old"></i> -->
    <script>a.id='cd'; b.setAttribute("id", "ring"); c.innerHTML='<b id="pk"></b>'; if(d.id==='no'){}</script>"""
    assert check.Scene(html).ids == {"cap", "cd", "ring", "pk"}


# --- whole episodes -------------------------------------------------------------------

def test_good_episode(episode):
    assert check.check(episode()) == []


def test_unknown_hide_id(episode):
    assert check.check(episode(SCRIPT.replace("[cap]", "[cap, porg]"))) == [
        "cover hide: no element with id 'porg' in scene.html"]


def test_hide_must_be_a_list(episode):
    assert "must be a list" in check.check(episode(SCRIPT.replace("[cap]", "cap")))[0]


def test_cover_is_optional(episode):
    assert check.check(episode(SCRIPT.split("cover:")[0])) == []


def test_good_mix_block(episode):
    assert check.check(episode(SCRIPT + "mix:\n  cues:\n    - {sound: pop, at: CAP.0.0}\n")) == []


def test_bad_mix_block_is_reported(episode):
    problems = check.check(episode(SCRIPT + "mix:\n  cues:\n    - {sound: kazoo, at: 1}\n"))
    assert len(problems) == 1 and "unknown sound 'kazoo'" in problems[0]


def test_broken_yaml_still_checks_the_scene(episode):
    problems = check.check(episode('lines: ["a', "<p></p>"))
    assert len(problems) == 2
    assert "does not load" in problems[0] and "must define window.render" in problems[1]


def test_missing_scene_and_lines(tmp_path):
    (tmp_path / "script.yaml").write_text("voice: x\n")
    assert check.check(tmp_path) == ["script has no lines or segments", "scene.html is missing"]


@pytest.mark.parametrize("folder", EPISODES, ids=lambda p: f"{p.parts[-3]}/{p.name}")
def test_every_real_episode_passes(folder):
    assert check.check(folder) == []


# --- CLI ------------------------------------------------------------------------------

def test_cli_checks_everything_by_default(capsys):
    assert cli.main(["check"]) == 0
    out = capsys.readouterr().out
    assert "ok    dotd/vancomycin" in out and f"{len(EPISODES)} checked, all good" in out


def test_cli_checks_one_format(capsys):
    assert cli.main(["check", "dotd"]) == 0
    out = capsys.readouterr().out
    assert "dotd/gtn" in out and "qa/" not in out


def test_cli_reports_problems_and_exits_1(episode, capsys):
    folder = episode(scene="<p></p>")
    assert cli.main(["check", "dotd", str(folder)]) == 1
    out = capsys.readouterr().out
    assert f"FAIL  dotd/{folder.name}" in out and "1 of 1 episodes have problems" in out


def test_cli_unknown_format():
    with pytest.raises(SystemExit, match="unknown format"):
        cli.main(["check", "nope"])
