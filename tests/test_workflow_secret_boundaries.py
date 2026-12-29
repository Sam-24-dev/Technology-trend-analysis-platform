"""Pin which workflow jobs and steps may receive operational secrets.

Static guarantees only. Environment branch rules and environment secrets live in
repository settings and are verified during configuration, not here.
"""

import re
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"
CHECKOUT_PYTHON = ["actions/checkout", "actions/setup-python"]
PUBLISH = ("weekly-publication", "TTAP_APP_PRIVATE_KEY", "Obtain scoped GitHub App token", CHECKOUT_PYTHON)
EXPECTED = {
    ("etl_semanal.yml", "job_stackoverflow"): (
        "stackoverflow-extraction", "STACKOVERFLOW_KEY", "Extract mandatory Stack Overflow datasets",
        CHECKOUT_PYTHON + ["actions/upload-artifact"]),
    ("etl_semanal.yml", "job_publish"): PUBLISH,
    ("weekly_publication_recovery.yml", "recover"): PUBLISH,
}
TRIGGERS = {"etl_semanal.yml": {"schedule", "workflow_dispatch"},
            "weekly_publication_recovery.yml": {"schedule", "workflow_run"}}


def _workflows():
    # Full-line comments are dropped so they cannot split or hide a block.
    return {path.name: re.sub(r"(?m)^[ \t]*#.*\n", "", path.read_text(encoding="utf-8-sig"))
            for path in sorted(WORKFLOWS.glob("*.y*ml"))}


def _job(text, name):
    body = text.split(f"\n  {name}:\n", 1)[1]
    return re.split(r"(?m)^  \S", body, maxsplit=1)[0]


def _secret_names(text):
    names = []
    for expression in re.findall(r"\$\{\{(.*?)\}\}", text, flags=re.S):
        if re.search(r"\bsecrets\b", expression, flags=re.I):
            # Only the plain form: no index, filter, function or other capitalisation.
            match = re.fullmatch(r"\s*secrets\.([A-Za-z_]\w*)\s*", expression)
            assert match, expression
            names.append(match.group(1))
    return sorted(name for name in names if name != "GITHUB_TOKEN")


def test_no_other_workflow_text_uses_an_environment_or_a_secret():
    # Counted per file, so a job the helpers cannot isolate is still caught.
    for name, text in _workflows().items():
        expected = [value for key, value in EXPECTED.items() if key[0] == name]
        assert len(re.findall(r"\benvironment[\"']?[ \t]*:", text)) == len(expected), name
        assert _secret_names(text) == sorted(value[1] for value in expected), name
        assert not re.search(r"\bsecrets[\"']?[ \t]*:", text, flags=re.I), name


def test_each_secret_reaches_only_its_step_in_a_job_running_the_base_code():
    for (name, job), (environment, secret, step_name, actions) in EXPECTED.items():
        body = _job(_workflows()[name], job)
        assert re.findall(r"(?m)^    environment:[ \t]*(.*?)[ \t]*$", body) == [environment], job
        header, *steps = re.split(r"(?m)^      - ", body)
        holders = [step for step in steps if _secret_names(step)]
        assert not _secret_names(header) and len(holders) == 1, job
        assert holders[0].startswith(f"name: {step_name}\n") and _secret_names(holders[0]) == [secret], job
        assert re.findall(r"\buses:[ \t]*([^@\s]+)@[0-9a-f]{40}\b", body) == actions, job
        assert body.count("uses:") == len(actions), job
        # A foreign ref or a restored cache could run unreviewed code beside the secret.
        assert not re.search(r"\b(ref|cache|repository)[ \t]*:", body), job


def test_credential_workflows_keep_their_triggers_and_read_only_permissions():
    for name, triggers in TRIGGERS.items():
        text = _workflows()[name]
        block = re.search(r"(?m)^on:[ \t]*\n((?:(?:[ \t].*)?\n)+)", text).group(1)
        assert set(re.findall(r"(?m)^  ([\w-]+):", block)) == triggers, name
        permissions = re.search(r"(?m)^permissions:[ \t]*\n((?:  .*\n)+)", text).group(1)
        assert sorted(line.strip() for line in permissions.splitlines()) == [
            "actions: read", "contents: read", "pull-requests: read"], name
    for name, job in EXPECTED:
        assert not re.search(r"(?m)^    permissions:", _job(_workflows()[name], job)), job
