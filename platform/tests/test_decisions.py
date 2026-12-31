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
    ("module `billing`, `biling`", ("billing",), False, True),
    ("how invoices are numbered", (), False, True),
    ("", (), False, True),
    ("project | module `<name>`, `<name>`", (), False, True),
])
def test_a_scope_is_read_and_what_is_not_is_said(root, scope, names, project, unread):
    record(root, "adr/0001-keep.md", scope)
    (one,) = decisions.accepted(root)
    assert (one.modules, one.project, bool(one.unread)) == (names, project, unread), one


def test_only_accepted_records_govern(root):
    for number, status in enumerate(("Accepted (2026-01-05)", "Proposed", "Superseded by ADR-0009", "Abandoned",
                                     "Proposed | Accepted | Superseded by ADR-YYYY | Abandoned"), 1):
        record(root, f"adr/000{number}-x.md", "module `billing`", status)
    record(root, "adr/README.md", "project")
    assert [one.path for one in decisions.accepted(root)] == ["docs/adr/0001-x.md"]


def test_a_product_decision_names_its_modules_affected(root):
    record(root, "pdr/0001-invoice.md", "`billing`", field="Modules affected")
    assert decisions.accepted(root)[0].modules == ("billing",)
    assert "docs/pdr/0001-invoice.md — Keep it" in "\n".join(decisions.governing(root, "billing"))
    assert decisions.governing(root, "orders") == []


def test_beyond_a_few_project_wide_decisions_the_command_lists_them(root):
    for number in range(1, decisions.SHOWN + 2):
        record(root, f"adr/000{number}-x.md", "project")
    record(root, "adr/0009-odd.md", "elsewhere")
    said = "\n".join(decisions.governing(root, "billing"))
    assert "6 accepted decisions cover the whole project and 1 accepted decision cannot be tied" in said, said
    assert "nstack modules --docs billing" in said and "0001-x" not in said, said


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


def test_a_claim_shows_the_decisions_about_its_deliverable_s_module(shared, capsys):  # noqa: F811
    alice = clone(shared, "alice")
    assert hold.claim(alice, "D1", session="s", person="@alice") == 0
    assert "ccepted decisions" not in capsys.readouterr().out  # none recorded, nothing said
    _, data = hold.plan.accepted_cycle(alice)
    name = next(item["module"] for item in data["deliverables"] if item["id"] == "D1")
    module(alice, name)
    record(alice, "adr/0001-cents.md", f"module `{name}`")
    assert hold.claim(alice, "D1", session="s", person="@alice") == 0  # renewed: a session restarted reads them again
    out = capsys.readouterr().out
    assert f"Accepted decisions about {name}, which govern a change to it:\n  docs/adr/0001-cents.md" in out, out
    assert hold.claim(alice, "#7", session="s", person="@alice") == 0
    assert "nstack modules --docs <module>" in capsys.readouterr().out
