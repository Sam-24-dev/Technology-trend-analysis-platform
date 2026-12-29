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
    ("credential_probe.yml", "publisher"): (
        "weekly-publication", "TTAP_APP_PRIVATE_KEY", "Check the publisher App key", ["actions/checkout"]),
    ("credential_probe.yml", "stackoverflow"): (
        "stackoverflow-extraction", "STACKOVERFLOW_KEY", "Check the Stack Overflow key", ["actions/checkout"]),
}
PROBE_GATE = ("github.repository == 'Sam-24-dev/Technology-trend-analysis-platform' && github.ref == 'refs/heads/main' "
              "&& github.actor == 'Sam-24-dev' && github.triggering_actor == 'Sam-24-dev'")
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


def test_credential_probe_only_starts_by_hand_for_the_owner_on_main():
    text = _workflows()["credential_probe.yml"]
    block = re.search(r"(?m)^on:[ \t]*\n((?:(?:[ \t].*)?\n)+)", text).group(1)
    assert block.strip() == "workflow_dispatch:"
    assert re.findall(r"(?m)^[ \t]*permissions:.*\n((?:  .*\n)+)", text) == ["  contents: read\n"]
    assert len(re.findall(r"\bpermissions[\"']?[ \t]*:", text)) == 1
    jobs = re.findall(r"(?m)^  ([\w-]+):[ \t]*$", text.split("\njobs:\n", 1)[1])
    assert jobs == ["publisher", "stackoverflow"]
    # Nothing may mask a failure or change how Node runs beside a secret.
    assert not re.search(r"continue-on-error|\b(shell|defaults|container|services)[ \t]*:|NODE_", text)
    assert len(re.findall(r"\benv[\"']?[ \t]*:", text)) == 2
    keys = {"app": ["persist-credentials", "TTAP_APP_ID", "TTAP_APP_INSTALLATION_ID", "TTAP_APP_PRIVATE_KEY"],
            "stackoverflow": ["persist-credentials", "STACKOVERFLOW_KEY"]}
    for job, mode in zip(jobs, keys):
        body = _job(text, job)
        assert re.findall(r"(?m)^          ([\w-]+):", body) == keys[mode], job
        assert re.findall(r"(?m)^    if:[ \t]*(.*?)[ \t]*$", body) == [PROBE_GATE], job
        assert re.findall(r"(?m)^[ \t]+(?:- )?run:[ \t]*(.*?)[ \t]*$", body) == [
            f"node scripts/credential_probe.cjs {mode}"], job
        assert "persist-credentials: false" in body and "github.token" not in body, job


def test_credential_probe_script_has_no_way_to_write_or_mint_tokens():
    script = (WORKFLOWS.parents[1] / "scripts/credential_probe.cjs").read_text(encoding="utf-8")
    assert re.findall(r"method:\s*(\S+?),", script) == ["'GET'"]
    assert script.count("fetcher(") == 1 and not re.search(r"\bfetch\(|\bimport\b", script)
    assert re.findall(r"require\((.*?)\)", script) == ["'node:crypto'", "'node:util'"]
    assert not re.search(r"access_tokens|POST|PATCH|PUT|DELETE|writeFile|appendFile|child_process", script)
