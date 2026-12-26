"""GitHub issue forms and the PR template stay valid and in step with the repo.

GitHub only reports a broken issue form when someone opens "New issue", so these tests check the
schema rules it enforces (https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-githubs-form-schema)
and that the commands the PR template asks for are the ones CI runs.
"""
import re

import pytest
import yaml

from conftest import ROOT

GITHUB = ROOT / ".github"
FORMS = sorted(p for p in (GITHUB / "ISSUE_TEMPLATE").glob("*.yml") if p.name != "config.yml")
PR_TEMPLATE = GITHUB / "pull_request_template.md"

FIELD_TYPES = {"markdown", "input", "textarea", "dropdown", "checkboxes"}
NEEDS_LABEL = FIELD_TYPES - {"markdown"}


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_the_expected_forms_exist():
    assert {p.stem for p in FORMS} == {"bug_report", "engineering_task", "content_change"}


@pytest.mark.parametrize("path", FORMS, ids=lambda p: p.stem)
def test_form_follows_github_schema(path):
    form = load(path)
    assert set(form) <= {"name", "description", "title", "labels", "assignees", "projects", "type", "body"}
    assert form["name"].strip() and form["description"].strip()
    assert isinstance(form.get("labels", []), list)
    body = form["body"]
    assert body and any(f["type"] != "markdown" for f in body), "a form needs at least one input"

    ids = []
    for field in body:
        assert field["type"] in FIELD_TYPES, field
        attrs = field["attributes"]
        if field["type"] == "markdown":
            assert attrs["value"].strip()
            assert "id" not in field and "validations" not in field
            continue
        assert attrs["label"].strip(), field
        if "id" in field:
            assert re.fullmatch(r"[A-Za-z0-9_-]+", field["id"]), field["id"]
            ids.append(field["id"])
        if field["type"] == "dropdown":
            options = attrs["options"]
            assert options and len(options) == len(set(options)), "dropdown options must be unique"
        if field["type"] == "checkboxes":
            assert all(o["label"].strip() for o in attrs["options"])
        assert set(field.get("validations", {})) <= {"required"}
    assert len(ids) == len(set(ids)), f"duplicate ids in {path.name}"
    labels = [f["attributes"]["label"] for f in body if f["type"] in NEEDS_LABEL]
    assert len(labels) == len(set(labels)), f"duplicate labels in {path.name}"


def test_config_disables_blank_issues_and_links_are_https():
    config = load(GITHUB / "ISSUE_TEMPLATE" / "config.yml")
    assert config["blank_issues_enabled"] is False
    for link in config.get("contact_links", []):
        assert link["name"] and link["about"] and link["url"].startswith("https://")


def test_engineering_task_must_confirm_no_content_change():
    form = load(GITHUB / "ISSUE_TEMPLATE" / "engineering_task.yml")
    boxes = [o for f in form["body"] if f["type"] == "checkboxes" for o in f["attributes"]["options"]]
    assert any("pharmacology content" in o["label"] and o.get("required") for o in boxes)


def test_content_change_asks_for_a_source_and_reviewer():
    form = load(GITHUB / "ISSUE_TEMPLATE" / "content_change.yml")
    fields = {f.get("id"): f for f in form["body"]}
    assert fields["source"]["validations"]["required"] is True
    review = fields["review"]["attributes"]["options"]
    assert any("reviewer" in o["label"] and o.get("required") for o in review)


def test_pr_template_links_an_issue_and_asks_about_content():
    text = PR_TEMPLATE.read_text(encoding="utf-8")
    assert text.startswith("Closes #")
    assert "pharmacology content" in text and "reviewer" in text
    assert "BACKLOG.md" in text


def test_pr_template_commands_are_the_ones_ci_runs():
    text = PR_TEMPLATE.read_text(encoding="utf-8")
    asked = set(re.findall(r"- \[ \] `([^`]+)`", text))
    ci = load(GITHUB / "workflows" / "ci.yml")
    runs = " ".join(step.get("run", "") for job in ci["jobs"].values() for step in job["steps"])
    assert asked == {"ruff check .", "mypy", 'pytest -m "not browser"', "pytest -m browser"}
    for command in asked:
        assert command.removesuffix(" .") in runs, f"CI no longer runs {command!r}"
