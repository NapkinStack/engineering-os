"""The accepted decisions about a module, read from the records and said where the work starts (D453)."""

from __future__ import annotations

import pytest

from napkinstack import cli, decisions, hold, modules
from test_hold import clone, git, shared  # noqa: F401 — shared is a fixture


def module(root, name: str) -> None:
    folder = root / "modules" / name
    folder.mkdir(parents=True)
    (folder / "MANIFEST.yaml").write_text(f"module:\n  name: {name}\n", encoding="utf-8")


def record(root, name: str, scope: str, status: str = "Accepted", field: str = "Scope", title: str = "Keep it") -> None:
    path = root / "docs" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {title}\n\n- **Status**: {status}\n- **Date**: 2026-01-05\n- **{field}**: {scope}\n"
                    "- **Reversibility**: easy\n\n## Context\n\n- **Scope**: project\n", encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    for name in ("billing", "orders"):
        module(tmp_path, name)
    return tmp_path


@pytest.mark.parametrize("scope, names, project, unread", [
    ("project", (), True, False),
    ("the whole project", (), True, False),
    ("module `billing`", ("billing",), False, False),
    ("module billing", ("billing",), False, False),
    ("modules `billing`, `orders`", ("billing", "orders"), False, False),
    ("modules billing and orders", ("billing", "orders"), False, False),
    ("module `billing`,\n  `orders`", ("billing", "orders"), False, False),
    ("`modules/billing/`", ("billing",), False, False),
    ("module `billing`, `biling`", ("billing", "biling"), False, True),
    ("how invoices are numbered", ("how invoices are numbered",), False, True),
    ("", (), False, True),
    ("project | module `<name>`, `<name>`", (), False, True),
    ("`project`", (), True, False),
    ("**project**", (), True, False),
    ("project — the engine, its `billing` module aside", (), True, False),
    ("project-x, billing", ("project-x", "billing"), False, True),
    ("project module `billing`", ("billing",), False, False),
    ("a project of the billing team", ("a project of the billing team",), False, True),
    ("project, `billing`", ("billing",), True, False),
    ("billing & orders", ("billing", "orders"), False, False),
    ("billing; orders", ("billing", "orders"), False, False),
    ("billing or orders", ("billing", "orders"), False, False),
    ("billing module", ("billing",), False, False),
    ("`billing`,\n`orders`", ("billing", "orders"), False, False),
    ("\n  - billing\n  - orders", ("billing", "orders"), False, False),
])
def test_a_scope_is_read_and_what_is_not_is_said(root, scope, names, project, unread):
    record(root, "adr/0001-keep.md", scope)
    (one,) = decisions.accepted(root)
    assert (one.names, one.project, bool(one.unread)) == (names, project, unread), one


def test_only_accepted_records_govern(root):
    for number, status in enumerate(("Accepted (2026-01-05)", "Proposed", "Superseded by ADR-0009", "Abandoned",
                                     "Accepted, superseded by ADR-0002", "Accepted then superseded by ADR-0002",
                                     "Proposed | Accepted | Superseded by ADR-YYYY | Abandoned"), 1):
        record(root, f"adr/000{number}-x.md", "module `billing`", status)
    record(root, "adr/README.md", "project")
    assert [one.path for one in decisions.accepted(root)] == ["docs/adr/0001-x.md"]


def test_a_replacing_decision_governs(root):
    record(root, "adr/0002-x.md", "module `billing`", "Accepted, supersedes ADR-0001")
    assert [one.unread for one in decisions.accepted(root)] == [""]


@pytest.mark.parametrize("text", [
    "\ufeff# Keep it\n\n- **Status:** Accepted\n- **Scope:** `billing`\n",
    "# Keep it\n\n* **Status**: Accepted\n* **Scope**: `billing`\n",
    "# Keep it\n\nStatus: _Accepted_\nScope: billing\n",
    "# Keep it\n\n- **Status**: **Accepted**\n- **Scope**: `billing`\n",
    "# Keep it\n\n## Status\n\nAccepted\n\n## Scope\n\n- billing\n\n## Context\n\nStatus: Proposed\n",
    "---\nstatus: accepted\nscope: billing\n---\n\n# Keep it\n",
    "# Keep it\n\n<!--\n- **Status**: Proposed\n-->\n- **Status**: Accepted\n- **Scope**: `billing`\n",
])
def test_the_usual_ways_to_write_a_record_are_read(root, text):
    (root / "docs/adr").mkdir(parents=True)
    (root / "docs/adr/0001-keep.md").write_text(text, encoding="utf-8")
    (one,) = decisions.accepted(root)
    assert (one.title, one.names, one.unread) == ("Keep it", ("billing",), ""), one


def test_a_record_nobody_can_read_is_listed_never_dropped_and_never_a_failure(root, capsys, monkeypatch):
    record(root, "adr/0001-x.md", "`billing`", "In force")
    record(root, "adr/0005-x.md", "`billing`", "Accepted | Proposed")
    (root / "docs/adr/0002-x.md").write_text("# No field\n", encoding="utf-8")
    (root / "docs/adr/0003-x.md").write_text("# Wide\n\n- **Status**: Accepted\n", encoding="utf-16")
    record(root, "adr/0004-x.md", "`billing`")
    read = type(root).read_text

    def refused(path, *args, **kwargs):
        if path.name == "0004-x.md":
            raise PermissionError(13, "Permission denied")
        return read(path, *args, **kwargs)
    monkeypatch.setattr(type(root), "read_text", refused)
    assert decisions.show(root) == 0
    out = capsys.readouterr().out
    for number, why in ((1, "its status is none"), (2, "it says no status"), (3, "it says no status"), (4, "it cannot be read"),
                        (5, "its status is none")):
        assert any(f"000{number}-x.md" in line and why in line for line in out.splitlines()), out
    assert "5 decisions cannot be tied" in "\n".join(decisions.governing(root, "billing"))


def test_two_modules_of_one_name_are_both_shown_and_a_folder_names_one(root, capsys):
    for base in ("modules", "services"):
        (root / base / "api").mkdir(parents=True)
        (root / base / "api/MANIFEST.yaml").write_text("module:\n  name: api\n", encoding="utf-8")
    record(root, "adr/0001-both.md", "`api`")
    record(root, "adr/0002-one.md", "`services/api`")
    assert decisions.show(root, "api") == 0
    first, second = capsys.readouterr().out.split("api  services/api")
    assert "api  modules/api" in first and "0001-both" in first and "0002-one" not in first
    assert "0001-both" in second and "0002-one" in second and "cannot" not in second
    assert decisions.show(root, "services/api/") == 0
    assert "modules/api" not in capsys.readouterr().out


def test_a_product_decision_names_its_modules_affected(root):
    record(root, "pdr/0001-invoice.md", "`billing`", field="Modules affected")
    assert decisions.accepted(root)[0].names == ("billing",)
    assert "docs/pdr/0001-invoice.md — Keep it" in "\n".join(decisions.governing(root, "billing"))
    assert decisions.governing(root, "orders") == []


def test_beyond_a_few_project_wide_decisions_the_command_lists_them(root):
    for number in range(1, decisions.SHOWN + 1):
        record(root, f"adr/000{number}-x.md", "project")
    assert "0005-x" in "\n".join(decisions.governing(root, "billing"))
    record(root, f"adr/000{decisions.SHOWN + 1}-x.md", "project")
    record(root, "adr/0009-odd.md", "elsewhere")
    said = "\n".join(decisions.governing(root, "billing"))
    assert "6 accepted decisions cover the whole project and 1 decision cannot be tied" in said, said
    assert "nstack modules --docs lists them" in said and "0001-x" not in said, said


def test_the_listing_shows_each_module_the_project_s_and_what_it_cannot_tie(root, capsys):
    (root / "modules/orders/AGENTS.md").write_text("# orders\n\n## Known traps\n\n<One line per trap.>\n", encoding="utf-8")
    record(root, "adr/0001-cents.md", "module `billing`", title="ADR-0001 — Keep cents")
    record(root, "adr/0002-lang.md", "project", title="ADR-0002 — One language")
    record(root, "adr/0003-odd.md", "elsewhere", title="ADR-0003 — Odd")
    assert cli.main(["modules", "--root", str(root), "--docs"]) == 0
    out = capsys.readouterr().out
    assert "billing  modules/billing  (no AGENTS.md)\n  docs/adr/0001-cents.md — ADR-0001 — Keep cents" in out, out
    assert "orders  modules/orders  (AGENTS.md, 1 of its sections still the template's)\n  no accepted" in out, out
    assert "Whole project:\n  docs/adr/0002-lang.md" in out and "ADR-0003 — Odd: its scope names no module of the project" in out, out
    assert cli.main(["modules", "--root", str(root), "--docs", "billing"]) == 0
    assert "modules/orders" not in capsys.readouterr().out
    assert cli.main(["modules", "--root", str(root), "--docs", "nowhere"]) == 1
    assert "Action: name one of billing, orders" in capsys.readouterr().out
    assert cli.main(["modules", "--root", str(root), "--docs", "--json"]) == 1


def test_a_new_module_is_told_the_project_s_decisions(root, capsys):
    record(root, "adr/0001-lang.md", "project")
    assert modules.create(root, "stock", "alice", "standard") == 0
    assert "Accepted decisions that cover the whole project:\n  docs/adr/0001-lang.md" in capsys.readouterr().out


def publish(folder) -> None:
    git(folder, "add", "docs")
    git(folder, "commit", "-q", "-m", "a decision")
    git(folder, "push", "-q", "origin", "HEAD:main")


def test_a_first_claim_shows_the_decisions_of_the_branch_it_starts_from(shared, capsys):  # noqa: F811
    alice, bob = clone(shared, "alice"), clone(shared, "bob")  # alice's checkout stays behind bob's decision
    _, data = hold.plan.accepted_cycle(alice)
    name = next(item["module"] for item in data["deliverables"] if item["id"] == "D1")
    record(bob, "adr/0001-cents.md", f"module `{name}`")
    record(bob, "adr/0002-odd.md", "elsewhere")
    publish(bob)
    record(alice, "adr/0003-mine.md", "project")  # in no commit: nobody accepted it
    for _ in ("first", "renewed: a session restarted reads them again"):
        assert hold.claim(alice, "D1", session="s", person="@alice") == 0
        out = capsys.readouterr().out
        assert f"Accepted decisions about {name}, which govern a change to it:\n  docs/adr/0001-cents.md — Keep it" in out, out
        assert "0003-mine" not in out and "1 decision cannot be tied to a module: nstack modules --docs lists" in out, out
    assert not (alice / "modules" / name).exists()
    assert hold.claim(alice, "#7", session="s", person="@alice") == 0
    assert "nstack modules --docs <module>" in capsys.readouterr().out


def test_a_claim_says_nothing_of_decisions_when_there_is_none(shared, capsys):  # noqa: F811
    alice = clone(shared, "alice")
    for ident in ("D1", "#7"):
        assert hold.claim(alice, ident, session="s", person="@alice") == 0
        out = capsys.readouterr().out
        assert "ecisions" not in out, out
