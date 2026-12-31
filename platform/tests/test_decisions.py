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
    ("`modules/billing/`", ("modules/billing",), False, False),
    ("module `billing`, `biling`", ("billing", "biling"), False, True),
    ("how invoices are numbered", ("how invoices are numbered",), False, True),
    ("", (), False, True),
    ("project | module `<name>`, `<name>`", (), False, True),
    ("`project`", (), True, False),
    ("**project**", (), True, False),
    ("project — the engine, its `billing` module aside", (), False, True),
    ("project — the engine and the skeleton (`nstack claim`)", (), True, False),
    ("project, except `billing`", (), False, True),
    ("project (except billing)", (), False, True),
    ("all modules that call `billing`", (), False, True),
    ("every module", (), True, False),
    ("`orders` — read by `billing`", ("orders",), False, True),
    ("billing — the invoices", ("billing",), False, False),
    ("project-wide", (), True, False),
    ("all modules", (), True, False),
    ("`billing`, orders", ("billing", "orders"), False, False),
    ("`billing`,\n  orders: carts only", ("billing", "orders"), False, False),
    ("`billing`, the invoices of a month", ("billing",), False, False),
    ("billing (invoices, credits)", ("billing",), False, False),
    ("[billing, orders]", ("billing", "orders"), False, False),
    ("[billing](../../modules/billing)", ("billing",), False, False),
    ("`orders`, not `billing`", (), False, True),
    ("Billing", ("Billing",), False, False),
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
    ("\n  - `billing` — invoices\n  - `orders` — carts", ("billing", "orders"), False, False),
    ("\n  - billing — invoices, credits\n  - orders - carts", ("billing", "orders"), False, False),
    ("`billing` — invoices, `orders` — carts", ("billing", "orders"), False, False),
    ("billing — invoices, orders — carts", ("billing",), False, True),
    ("`billing` — amounts shared with the shop and `orders` — read only", ("billing",), False, True),
    ("billing — totals come from the cart, orders — read only", ("billing",), False, True),
    ("`billing` — `Invoice`", ("billing",), False, False),
    ("every module (only those with a database)", (), False, True),
    ("every module, if it has a database", (), False, True),
    ("project — backend only", (), False, True),
    ("project (not just the backend)", (), True, False),
    ("every module in the repository", (), True, False),
    ("all the modules of this project", (), True, False),
    ("`billing` — invoices, `ledger` — books", ("billing", "ledger"), False, True),
    ("`billing` - `orders`", ("billing", "orders"), False, False),
    ("`billing` — invoices, credits and refunds", ("billing",), False, False),
    ("every module without a UI", (), False, True),
    ("every module that has a database", (), False, True),
    ("all modules without a UI", (), False, True),
    ("every module of the project", (), True, False),
    ("project (except the legacy importer)", (), False, True),
    ("project — not `legacy`", (), False, True),
])
def test_a_scope_is_read_and_what_is_not_is_said(root, scope, names, project, unread):
    record(root, "adr/0001-keep.md", scope)
    (one,) = decisions.accepted(root)
    assert (one.names, one.project, bool(one.unread)) == (names, project, unread), one


def test_only_accepted_records_govern(root):
    for number, status in enumerate(("Accepted (2026-01-05)", "Proposed", "Superseded by ADR-0009", "Abandoned",
                                     "Proposed | Accepted | Superseded by ADR-YYYY | Abandoned"), 1):
        record(root, f"adr/000{number}-x.md", "module `billing`", status)
    record(root, "adr/README.md", "project")
    assert [one.path for one in decisions.accepted(root)] == ["docs/adr/0001-x.md"]


@pytest.mark.parametrize("status", ["Superseded by ADR-0009 (accepted 2026-03-01)", "Proposed, still under discussion",
                                    "Rejected, in part because of cost", "❌ Rejected"])
def test_a_decision_plainly_not_in_force_is_no_doubt(root, status):
    record(root, "adr/0001-x.md", "`billing`", status)
    assert decisions.accepted(root) == []


def test_a_replacing_decision_governs(root):
    record(root, "adr/0002-x.md", "module `billing`", "Accepted, supersedes ADR-0001")
    assert [one.unread for one in decisions.accepted(root)] == [""]


@pytest.mark.parametrize("status", [
    "Accepted, superseded by ADR-0002", "Accepted, later rejected", "Accepted, then replaced with ADR-0002",
    "Accepted (replaces the deprecated ADR-0001)", "Accepted, obsolete since 2026", "Accepted, no longer applied",
    "Accepted (reversed by ADR-0009)", "Accepted, cancelled 2026-02", "Accepted, on hold", "Accepted\n- **Replaced by**: ADR-0009",
    "Superseded in part by ADR-0009", "Deprecated in part; still accepted for billing",
    "Accepted\n- **Superseded by**: ADR-0002", "Proposed 2026-01-05, accepted 2026-01-09",
    "Proposed 2026-01-05 (accepted 2026-01-09)", "Superseded for orders; still being applied to billing", "- [ ] Accepted",
    "~~Accepted~~", "~~Accepted~~ (see ADR-0009)", "[ ] Accepted", "❌ Accepted", "~~Proposed~~ Accepted",
    "Accepted\n- **Superseded by**: none\n- **Replaced by**: ADR-0009", "Superseded (still accepted for billing)",
])
def test_a_status_that_leaves_a_doubt_is_listed_and_never_said_to_govern(root, status):
    record(root, "adr/0001-x.md", "`billing`", status)
    (said,) = decisions.governing(root, "billing")
    assert "1 decision has an unclear status or scope: nstack modules --docs lists them" in said


def test_a_status_section_is_read_to_its_end_and_the_header_s_scope_wins(root):
    (root / "docs/adr").mkdir(parents=True)
    for number, text in enumerate(("## Status\n\nAccepted\n\nSuperseded by [2](0002.md)\n\n## Scope\n\n`billing`\n",
                                   "- **Status**: Accepted\n- **Superseded by**: none\n- **Modules affected**: `billing`\n\n## Scope\n\nProject invoices only\n",
                                   "## Status\n\nAccepted\n\n## Scope\n\n* billing\n\n* orders\n",
                                   "- **Status**: Accepted\n- **Scope**: `billing`\n- **Scope**: `orders`\n"), 1):
        (root / f"docs/adr/000{number}-x.md").write_text(f"# T\n\n{text}", encoding="utf-8")
    first, second, third, fourth = decisions.accepted(root)
    assert first.unread and not first.names
    assert (second.names, second.project, second.unread) == (("billing",), False, "")
    assert (third.names, third.unread) == (("billing", "orders"), "")
    assert fourth.names == ("billing",)


@pytest.mark.parametrize("name", ["ADR-0002-x.md", "002-x.md", "0003_x.md"])
def test_a_record_named_another_usual_way_is_read(root, name):
    record(root, f"adr/{name}", "`billing`")
    assert decisions.governing(root, "billing")


def test_a_module_named_project_and_a_record_naming_both(root):
    record(root, "adr/0001-x.md", "project, `billing`")
    assert "\n".join(decisions.governing(root, "billing")).count("0001-x") == 1
    module(root, "project")
    record(root, "adr/0002-x.md", "`project`")
    assert (decisions.accepted(root)[1].names, decisions.accepted(root)[1].project) == (("project",), False)


@pytest.mark.parametrize("text", [
    "\ufeff# Keep it\n\n- **Status:** Accepted\n- **Scope:** `billing`\n",
    "# Keep it\n\n* **Status**: Accepted\n* **Scope**: `billing`\n",
    "# Keep it\n\n- **Status**: ✅ Accepted\n- **Scope**: `billing`\n",
    "# Keep it\n\n## Status\n\n- **Accepted**\n\n## Scope\n\n- billing\n",
    "# Keep it\n\n## Status\n\n> Accepted\n\n## Scope\n\nbilling\n",
    "# Keep it\n\n- **Status**: [Accepted](x.md)\n- **Scope**: `billing`\n",
    "# Keep it\n\n- **Status**: - [x] Accepted\n- **Scope**: `billing`\n",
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
    for number, why in ((1, "its status is not plain"), (2, "it says no status"), (3, "it says no status"), (4, "it cannot be read"),
                        (5, "its status is not plain")):
        assert any(f"000{number}-x.md" in line and why in line for line in out.splitlines()), out
    assert "5 decisions have an unclear" in "\n".join(decisions.governing(root, "billing"))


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
    assert "6 accepted decisions cover the whole project and 1 decision has an unclear" in said, said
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
    git(folder, "add", "docs", "modules")
    git(folder, "commit", "-q", "-m", "a decision")
    git(folder, "push", "-q", "origin", "HEAD:main")


def test_a_first_claim_shows_the_decisions_of_the_branch_it_starts_from(shared, capsys):  # noqa: F811
    alice, bob = clone(shared, "alice"), clone(shared, "bob")  # alice's checkout stays behind bob's decision
    _, data = hold.plan.accepted_cycle(alice)
    name = next(item["module"] for item in data["deliverables"] if item["id"] == "D1")
    record(bob, "adr/0001-cents.md", f"module `{name}`")
    record(bob, "adr/0002-odd.md", "elsewhere")
    module(bob, "ledger")
    record(bob, "adr/0004-ledger.md", "`ledger`")  # a module the checkout behind does not have
    publish(bob)
    record(alice, "adr/0003-mine.md", "project")  # in no commit: nobody accepted it
    for _ in ("first", "renewed: a session restarted reads them again"):
        assert hold.claim(alice, "D1", session="s", person="@alice") == 0
        out = capsys.readouterr().out
        assert f"Accepted decisions about {name}, which govern a change to it:\n  docs/adr/0001-cents.md — Keep it" in out, out
        assert "0003-mine" not in out and "1 decision has an unclear status or scope: nstack modules --docs lists" in out, out
    assert not (alice / "modules" / name).exists()
    assert hold.claim(alice, "#7", session="s", person="@alice") == 0
    assert "nstack modules --docs <module>" in capsys.readouterr().out


def test_a_claim_says_nothing_of_decisions_when_there_is_none(shared, capsys):  # noqa: F811
    alice = clone(shared, "alice")
    for ident in ("D1", "#7"):
        assert hold.claim(alice, ident, session="s", person="@alice") == 0
        out = capsys.readouterr().out
        assert "ecisions" not in out, out
