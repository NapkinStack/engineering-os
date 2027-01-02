"""
Guardrail checks of the fitness functions: every rule proves it fails (P5) and names
itself (P6).

A compliant module is the baseline; each case degrades it in exactly one way and checks
that the expected rule is reported, with no Python traceback (D8). Run by
platform/tests/run.sh.
"""

from __future__ import annotations

import copy
import datetime
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from napkinstack import cli, skills
from napkinstack.fitness import boundaries, hygiene, manifests

YESTERDAY = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
LATER = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
VALID = {
    "module": {"name": "billing", "responsibility": "Bills the customers.",
               "owner": "acme/billing", "lifecycle": "active", "criticality": "standard",
               "user_facing": False},
    "provides": [], "consumes": [], "data": {"owns": [], "shared": []},
    "commands": {"check": "true", "test": "true"},
    "docs": {"readme": "README.md", "agents": "AGENTS.md"},
}


def degrade(base=VALID, **changes):
    """Copy of a manifest; `section__key=value`, `None` removes the key."""
    data = copy.deepcopy(base)
    for path, value in changes.items():
        target, keys = data, path.split("__")
        for key in keys[:-1]:
            target = target[key]
        if value is None:
            target.pop(keys[-1], None)
        else:
            target[keys[-1]] = value
    return data


def write_module(root: Path, name: str, manifest=VALID, sources: dict[str, str] | None = None) -> Path:
    folder = root / "modules" / name
    (folder / "tests").mkdir(parents=True)
    for file_ in ("AGENTS.md", "README.md"):
        (folder / file_).write_text("x\n", encoding="utf-8")
    text = manifest if isinstance(manifest, str) else yaml.safe_dump(manifest, allow_unicode=True)
    (folder / "MANIFEST.yaml").write_text(text, encoding="utf-8")
    for path, content in (sources or {}).items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(content, encoding="utf-8")
    return folder


def expect(code: int, output: str, rule: str, fails: bool) -> None:
    assert f"[{rule}]" in output, output
    assert code == (1 if fails else 0), output


def test_valid_manifest(tmp_path, capsys):
    write_module(tmp_path, "billing")
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out


MANIFEST_CASES = {
    "M1 folder without manifest": (lambda r: (r / "modules" / "orphan").mkdir(parents=True), "M1", True),
    "M2 missing field": (lambda r: write_module(r, "billing", degrade(module__owner=None)), "M2", True),
    "M2 manifest as a list (D8)": (lambda r: write_module(r, "billing", "- a\n- list\n"), "M2", True),
    "M2 module section as text (D8)": (lambda r: write_module(r, "billing", degrade(module="text")), "M2", True),
    "M2 commands section as text (D8)": (lambda r: write_module(r, "billing", degrade(commands="make")), "M2", True),
    "M3 lifecycle": (lambda r: write_module(r, "billing", degrade(module__lifecycle="unknown")), "M3", True),
    "M11 assembles a module that does not exist (D127)": (lambda r: write_module(r, "billing", {**VALID, "assembles": ["nowhere"]}), "M11", True),
    "M11 assembles itself": (lambda r: write_module(r, "billing", {**VALID, "assembles": ["billing"]}), "M11", True),
    "M11 assembles as text, not a list": (lambda r: write_module(r, "billing", {**VALID, "assembles": "customers"}), "M11", True),
    "M3 criticality": (lambda r: write_module(r, "billing", degrade(module__criticality="severe")), "M3", True),
    "M4 two sentences": (lambda r: write_module(r, "billing", degrade(module__responsibility="Bills. Chases.")), "M4", False),
    "M4 conjunction": (lambda r: write_module(r, "billing", degrade(
        module__responsibility="Bills customers and sends the monthly statements to the accounting team every single month.")), "M4", False),
    "M5 deprecated without a date": (lambda r: write_module(r, "billing", degrade(module__lifecycle="deprecated")), "M5", True),
    "M5 date passed": (lambda r: write_module(r, "billing", degrade(
        module__lifecycle="deprecated", module__deprecation={"removal_date": YESTERDAY})), "M5", True),
    "M2 a contract's version as a number (D36)": (lambda r: write_module(r, "billing", degrade(
        provides=[{"contract": "billing-api", "version": 1, "path": "contracts/billing-api/v1"}])), "M2", True),
    "M2 a stability nobody knows (D36)": (lambda r: write_module(r, "billing", degrade(
        provides=[{"contract": "billing-api", "version": "v1", "path": "contracts/billing-api/v1",
                   "stability": "Stable"}])), "M2", True),
    "M2 a consumed contract's module as a number (D36)": (lambda r: write_module(r, "billing", degrade(
        consumes=[{"contract": "customers-api", "version": "v1", "module": 7}])), "M2", True),
    "M6 deprecated contract without a date": (lambda r: write_module(r, "billing", degrade(
        provides=[{"contract": "billing-api", "version": "v1", "stability": "deprecated"}])), "M6", True),
    "M6 date passed": (lambda r: write_module(r, "billing", degrade(provides=[
        {"contract": "billing-api", "version": "v1", "stability": "deprecated", "removal_date": YESTERDAY}])), "M6", True),
    "M7 missing verb, the module holds code": (lambda r: write_module(
        r, "billing", degrade(commands={"check": "true"}), {"src/app.py": "x\n"}), "M7", True),
    "M8 runbook missing": (lambda r: write_module(r, "billing", degrade(module__criticality="high")), "M8", True),
    "M9 AGENTS.md missing": (lambda r: (write_module(r, "billing") / "AGENTS.md").unlink(), "M9", True),
    "M9 tests missing": (lambda r: (write_module(r, "billing") / "tests").rmdir(), "M9", True),
    "M10 user_facing missing": (lambda r: write_module(r, "billing", degrade(module__user_facing=None)), "M10", True),
    "M10 user_facing as text": (lambda r: write_module(r, "billing", degrade(module__user_facing="yes")), "M10", True),
    "M2 responsibility left as the template's, the module holds code (D51)": (lambda r: write_module(
        r, "billing", degrade(module__responsibility="TODO - describe this module's business "
                                                     "capability in one sentence."),
        {"src/app.py": "x\n"}), "M2", True),
}


@pytest.mark.parametrize(("prepare", "rule", "fails"), MANIFEST_CASES.values(), ids=MANIFEST_CASES.keys())
def test_manifests(tmp_path, capsys, prepare, rule, fails):
    prepare(tmp_path)
    code = manifests.run(tmp_path)
    output = capsys.readouterr().out
    expect(code, output, rule, fails)
    if fails:
        said = output[output.index(f"FAIL [{rule}]"):].split("\n  FAIL [", 1)[0]
        assert "Action:" in said, f"P6: the refusal names no action.\n{said}"
        place = r"modules/billing/(MANIFEST\.yaml:\d+|AGENTS\.md|tests/)" if rule != "M1" else r"modules/orphan/"
        assert re.search(place, said), f"P6: the refusal names no file and line.\n{said}"


def test_a_module_holding_only_its_description_declares_no_verb(tmp_path, capsys):
    """D33: nothing to check yet, so nothing to declare; docs/ and placeholders included."""
    folder = write_module(tmp_path, "billing", degrade(commands={}), {"docs/adr/0001.md": "x\n", "src/.gitkeep": ""})
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out
    (folder / "src" / "app.py").write_text("x\n", encoding="utf-8")
    assert manifests.run(tmp_path) == 1
    assert "[M7] billing" in capsys.readouterr().out


def test_a_generated_module_is_green_until_it_holds_code(tmp_path, capsys):
    """D51 against D33: the template's responsibility is refused from the module's first
    file of code, never before — a generator's output is green (Rails, Nx)."""
    assert cli.main(["new-module", "billing", "acme/billing", "standard", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out
    (tmp_path / "modules" / "billing" / "src" / "app.py").write_text("x\n", encoding="utf-8")
    assert manifests.run(tmp_path) == 1
    output = capsys.readouterr().out
    assert "[M2] billing" in output and "still the template's" in output, output


def test_new_module_between_two_cycles_names_the_cycle(tmp_path, capsys):
    """D47: the charter is accepted; sending the reader back to framing would be false."""
    from test_plan import framed

    framed(tmp_path, cycles={})
    assert cli.main(["new-module", "face", "acme/web", "standard", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "No accepted cycle: delivery work needs one (K1)" in output, output
    assert "unframed" not in output, output


def test_the_criticality_argument_answers_which_one_do_i_pick(tmp_path, capsys):
    """D70. `criticality` was a positional argument with `choices` and no help, while its two
    neighbours `name` and `owner` each had one. An agent had to type one of four words with no
    criteria at hand and no consequence shown, mid-task, so it took the prudent one: the pilot
    declared a read-only module holding no key and placing no order `high`, and paid six
    verification rounds for it.

    The help answers with consequences, not definitions, and the four values are all there."""
    import contextlib
    import io

    help_text = io.StringIO()
    with contextlib.redirect_stdout(help_text), contextlib.suppress(SystemExit):
        cli.main(["new-module", "--help"])
    shown = help_text.getvalue()
    for value in ("prototype", "standard", "high", "critical"):
        assert value in shown, shown
    assert "thrown away" in shown, shown        # what prototype means, not what it is called
    assert "money" in shown or "key" in shown, shown   # what critical means


def test_new_module_prints_what_the_value_costs_before_it_is_lived(tmp_path, capsys):
    """The consequence is shown where the choice is made, and so is the neighbour's: a reader who
    cannot see what the value below would change cannot judge the declaration (P6)."""
    assert cli.main(["new-module", "reader", "acme/web", "high", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "test sheet" in output, output
    assert "runbook" in output, output
    assert "At standard" in output, output
    assert "creation adr" in output.lower(), output


def test_new_module_says_what_its_pull_requests_will_need(tmp_path, capsys):
    """D33: green as created; the sheet and the cycle named from facts nstack holds."""
    from test_plan import framed

    assert cli.main(["new-module", "face", "acme/web", "standard", "--user-facing", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "carries a test sheet (user-facing)" in output and "The project is unframed" in output, output
    assert "(K1)" not in output, output          # no cycle rule is announced to a project that has no cycle
    for verb in ("check", "test"):
        assert cli.main([verb, "face", "--root", str(tmp_path)]) == 0
        assert f"face: holds only its description, nothing to {verb} yet." in capsys.readouterr().out
    framed(tmp_path)
    assert cli.main(["new-module", "back", "acme/web", "high", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "carries a test sheet (criticality high)" in output and "a ready deliverable of 01-first.md" in output, output


def test_the_first_edit_of_a_new_manifest_is_valid(tmp_path, capsys):
    """D40: uncommenting check and test, as M7 asks, gives a manifest M2 can read."""
    assert cli.main(["new-module", "billing", "acme/billing", "standard", "--root", str(tmp_path)]) == 0
    manifest = tmp_path / "modules" / "billing" / "MANIFEST.yaml"
    text = manifest.read_text(encoding="utf-8").replace("#  check:", "  check: 'true'").replace("#  test:", "  test: 'true'")
    manifest.write_text(text, encoding="utf-8")
    assert yaml.safe_load(text)["commands"] == {"check": "true", "test": "true"}
    capsys.readouterr()
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("value", ["severe", None])
def test_m8_says_an_unknown_criticality_is_read_as_the_strictest(tmp_path, capsys, value):
    """An unknown or missing value is judged as `critical` until M3 is satisfied (assurance.py).
    The refusal said "criticality=None requires an existing runbook", as if None had a price."""
    write_module(tmp_path, "billing", degrade(module__criticality=value))
    manifests.run(tmp_path)
    out = capsys.readouterr().out
    m8 = out[out.index("[M8]"):].split("FAIL [", 1)[0]
    assert "read as critical" in m8 and f"criticality={value} requires" not in m8, out


def test_m8_names_the_action(tmp_path, capsys):
    """P6: rule, file, action. The refusal named the requirement and not what to write where."""
    write_module(tmp_path, "billing", degrade(module__criticality="high"))
    manifests.run(tmp_path)
    assert "docs.runbook" in capsys.readouterr().out


def test_new_module_high_criticality_generates_a_runbook(tmp_path, capsys):
    """M8 requires a runbook from criticality=high on: the scaffolding must write it."""
    assert cli.main(["new-module", "demo", "acme/demo-team", "high", "--root", str(tmp_path)]) == 0
    assert (tmp_path / "modules" / "demo" / "docs" / "runbook.md").is_file(), capsys.readouterr().out
    capsys.readouterr()
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out


def test_new_module_user_facing(tmp_path, capsys):
    """PDR-0003: a module declares whether a user sees it; the flag writes it."""
    assert cli.main(["new-module", "face", "acme/web", "standard", "--user-facing", "--root", str(tmp_path)]) == 0
    manifest = yaml.safe_load((tmp_path / "modules" / "face" / "MANIFEST.yaml").read_text(encoding="utf-8"))
    assert manifest["module"]["user_facing"] is True, capsys.readouterr().out
    capsys.readouterr()
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out


CUSTOMERS = degrade(module__name="customers", module__owner="acme/customers")


def provides(manifest, module, versions=("v1",)):
    """The module provides `<module>-api` in each version, at contracts/<module>-api/<version>."""
    return {**manifest, "provides": [{"contract": f"{module}-api", "version": version,
                                      "path": f"contracts/{module}-api/{version}", "stability": "stable"}
                                     for version in versions]}


def consumes(manifest, module, version="v1"):
    return {**manifest, "consumes": [{"contract": f"{module}-api", "version": version, "module": module}]}


PRODUCER = provides(CUSTOMERS, "customers")
READS = {"src/client.py": 'SPEC = ROOT / "contracts" / "customers-api" / "v1" / "openapi.yaml"\n'}


def test_valid_boundaries(tmp_path, capsys):
    write_module(tmp_path, "billing")
    write_module(tmp_path, "customers", CUSTOMERS)
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


def test_a_contract_read_and_declared_is_the_real_graph(tmp_path, capsys):
    """D29: the only dependency allowed between modules is seen, and warns of nothing."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", consumes(VALID, "customers"), READS)
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 0
    output = capsys.readouterr().out
    assert "billing → customers (contract customers-api)" in output and "WARNING" not in output, output


@pytest.mark.parametrize("named", ["customers", "orders"])
def test_a_contract_two_modules_provide_is_consumed_from_either(tmp_path, capsys, named):
    """#871: the last manifest read was taken for the only producer, and B6 refused the other's name."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", {**VALID, "consumes": [
        {"contract": "customers-api", "version": "v1", "module": named}]}, READS)
    write_module(tmp_path, "customers", PRODUCER)
    write_module(tmp_path, "orders", provides(degrade(module__name="orders"), "customers"))
    code, output = boundaries.run(tmp_path), capsys.readouterr().out
    assert code == 0 and f"billing → {named} (contract customers-api)" in output, output


def test_the_graph_shows_the_provider_named_for_a_later_version(tmp_path, capsys):
    """#871's reviewer: the graph took the first version's last provider, and a circle nobody declared."""
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2")
    write_module(tmp_path, "billing", consumes(VALID, "customers", "v2"),
                 {"src/client.py": 'B = "contracts/customers-api/v2/x"\n'})
    for name in ("customers", "orders"):
        write_module(tmp_path, name, provides(degrade(module__name=name), "customers", ("v1", "v2")))
    code, output = boundaries.run(tmp_path), capsys.readouterr().out
    assert code == 0 and "billing → customers (contract customers-api)" in output, output


# A contract whose versions come from two modules: `customers` provides v1, `orders` provides v2.
@pytest.mark.parametrize(("consumed", "sources", "back", "edges", "circle"), [
    ({"v2": "orders"}, {"src/client.py": 'B = "contracts/customers-api/v2/x"\n'}, "orders",
     ["orders"], "billing → orders → billing"),
    ({"v2": "orders"}, {"src/client.py": 'B = "contracts/customers-api/v2/x"\n'}, "customers", ["orders"], None),
    ({"v2": "orders"}, {"src/client.py": 'B = ROOT / "contracts" / "customers-api" / "v2"\n'}, "orders",
     ["orders"], "billing → orders → billing"),
    ({"v1": "customers", "v2": "orders"}, {"src/client.py": 'A = "contracts/customers-api/v1/x"\n'
                                           'B = "contracts/customers-api/v2/x"\n'}, "orders",
     ["customers", "orders"], "billing → orders → billing")],
    ids=["a circle is seen", "no circle is invented", "the path in pieces", "both versions read"])
def test_the_graph_follows_the_version_read(tmp_path, capsys, consumed, sources, back, edges, circle):
    """D480: the graph took the contract's first version, whichever the consumer reads: a circle through
    the later version's provider was not seen, and one through the first's was made up."""
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2", "billing-api/v1")
    write_module(tmp_path, "billing", {**provides(VALID, "billing"), "consumes": [
        {"contract": "customers-api", "version": version, "module": module} for version, module in consumed.items()]},
        sources)
    for name, version in (("customers", "v1"), ("orders", "v2")):
        producer = provides(degrade(module__name=name), "customers", (version,))
        write_module(tmp_path, name, *((consumes(producer, "billing"), {"src/c.py": 'A = "contracts/billing-api/v1/x"\n'})
                                       if name == back else (producer,)))
    code, output = boundaries.run(tmp_path), capsys.readouterr().out
    shown = ", ".join(f"{name} (contract customers-api)" for name in edges)
    assert f"  billing → {shown}\n" in output and code == (1 if circle else 0), output
    assert (f"[B3] {circle}" in output) if circle else "FAIL" not in output, output


def two_providers(root: Path, billing: dict, line: str, back: str) -> None:
    """`customers` provides customers-api v1, `orders` v2; `back` reads billing's contract."""
    write_contract(root, "customers-api/v1", "customers-api/v2", "customers-api/v10", "billing-api/v1")
    write_module(root, "billing", billing, {"src/client.py": line})
    for name, versions in (("customers", ("v1",)), ("orders", ("v2", "v10"))):
        producer = provides(degrade(module__name=name), "customers", versions)
        write_module(root, name, *((consumes(producer, "billing"), {"src/c.py": 'A = "contracts/billing-api/v1/x"\n'})
                                   if name == back else (producer,)))


def entries(**consumed: str) -> list[dict]:
    return [{"contract": "customers-api", "version": version, "module": module} for version, module in consumed.items()]


@pytest.mark.parametrize(("consumed", "line"), [
    ({"v1": "customers", "v2": "orders"}, 'B = ROOT / "contracts" / "customers-api" / "v2"\n'),
    ({"v10": "orders"}, 'B = "contracts/customers-api/v10/x"\n')], ids=["in pieces", "v10 is not v1"])
def test_a_line_that_names_a_version_reads_no_other(tmp_path, capsys, consumed, line):
    """D480's reviewer: the version's provider alone is read, so no circle is invented through another's."""
    two_providers(tmp_path, {**provides(VALID, "billing"), "consumes": entries(**consumed)}, line, "customers")
    code, output = boundaries.run(tmp_path), capsys.readouterr().out
    assert code == 0 and "  billing → orders (contract customers-api)\n" in output, output


@pytest.mark.parametrize("line", ['A = "contracts/customers-api/v1/x"\n', 'A = D / "contracts" / "customers-api" / "v1"\n'])
def test_a_module_that_provides_a_version_reads_another_modules(tmp_path, capsys, line):
    """D480: providing one version hid every read of the contract: a circle unseen, and a false B4."""
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2")
    write_module(tmp_path, "customers", {**PRODUCER, "consumes": entries(v2="orders")},
                 {"src/c.py": 'B = "contracts/customers-api/v2/x"\n'})
    write_module(tmp_path, "orders", {**provides(degrade(module__name="orders"), "customers", ("v2",)),
                                      "consumes": entries(v1="customers")}, {"src/c.py": line})
    code, output = boundaries.run(tmp_path), capsys.readouterr().out
    assert code == 1 and "[B3] customers → orders → customers" in output and "[B4]" not in output, output


def test_a_deprecated_provider_is_said_beside_an_active_one(tmp_path, capsys):
    """D480's audit: of two providers of one version, B8 judged the first one named for both."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", {**VALID, "consumes": [*entries(v1="customers"), *entries(v1="orders")]}, READS)
    write_module(tmp_path, "customers", PRODUCER)
    write_module(tmp_path, "orders", provides(degrade(module__name="orders", module__lifecycle="deprecated"), "customers"))
    boundaries.run(tmp_path)
    assert "from 'orders', which is deprecated" in capsys.readouterr().out


def write_contract(root: Path, *versions: str) -> None:
    """Contract documents under contracts/, the module that holds them in every project."""
    (root / "contracts").mkdir(exist_ok=True)
    (root / "contracts" / "MANIFEST.yaml").write_text("module: {name: contracts}\n", encoding="utf-8")
    for version in versions:
        (root / "contracts" / version).mkdir(parents=True)
        (root / "contracts" / version / "openapi.yaml").write_text("openapi: 3.1.0\n", encoding="utf-8")


BOUNDARY_CASES = {
    "B1 a contract read without being declared (P3)": ({
        "billing": (VALID, READS), "customers": (PRODUCER, {})}, "B1", True),
    "B1 another version than the one consumed": ({
        "billing": (consumes(VALID, "customers"), {"src/client.py": 'SPEC = "contracts/customers-api/v2"\n'}),
        "customers": (provides(CUSTOMERS, "customers", ("v1", "v2")), {})}, "B1", True),
    "B2 an import of another module": ({
        "billing": (VALID, {"src/app.py": "from modules.customers.api import customer\n"}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B2 its package, even with its contract consumed": ({
        "billing": (consumes(VALID, "customers"), {**READS, "src/app.py": "from customers.models import Customer\n"}),
        "customers": (PRODUCER, {})}, "B2", True),
    "B2 internal implementation": ({
        "billing": (VALID, {"src/app.js": 'import { db } from "../customers/src/db";\n'}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B2 a path into its folder, whatever the line (P2)": ({
        "billing": (VALID, {"src/app.py": 'sys.path.insert(0, "../customers/src")\n'}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B2 its package named by code_name": ({
        "billing": (VALID, {"src/App.java": "import com.acme.customers.Customer;\n"}),
        "customers": (degrade(CUSTOMERS, module__code_name="com.acme.customers"), {})}, "B2", True),
    "B2 a Go import block (D41)": ({
        "billing": (VALID, {"src/app.go": 'import (\n\t"fmt"\n\t"example.com/shop/modules/customers"\n)\n'}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B2 the module imported from the root package (D41)": ({
        "billing": (VALID, {"src/app.py": "from modules import customers\n"}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B2 a path dependency in a build file": ({
        "billing": (VALID, {"pyproject.toml": 'customers = { path = "../customers" }\n'}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B2 a module named like Python's standard library, imported from its root (D258)": ({
        "billing": (VALID, {"src/app.py": "from modules.platform import cluster\n"}),
        "platform": (degrade(CUSTOMERS, module__name="platform"), {})}, "B2", True),
    "B2 its package, in another language, named like Python's standard library (D258)": ({
        "billing": (VALID, {"src/app.rs": "use platform::cluster;\n"}),
        "platform": (degrade(CUSTOMERS, module__name="platform"), {})}, "B2", True),
    "B2 a dotted package that only begins like the standard library (D258)": ({
        "billing": (VALID, {"src/app.py": "from email.service import send\n"}),
        "mail": (degrade(CUSTOMERS, module__name="mail", module__code_name="email.service"), {})}, "B2", True),
    "B3 circular dependency": ({
        "billing": (VALID, {"src/app.py": "from modules.customers.api import customer\n"}),
        "customers": (CUSTOMERS, {"src/app.py": "from modules.billing.api import invoice\n"})},
        "B3", True),
    "B4 a contract consumed and never read": ({
        "billing": (consumes(VALID, "customers"), {}), "customers": (PRODUCER, {})}, "B4", False),
    "B5 another module's table": ({
        "billing": (degrade(data={"owns": ["invoices"], "shared": []}), {}),
        "customers": (CUSTOMERS, {"src/query.py": 'SQL = "SELECT * FROM invoices"\n'})}, "B5", True),
    "B6 a consumed contract nobody provides": ({
        "billing": (consumes(VALID, "customers"), READS), "customers": (CUSTOMERS, {})}, "B6", True),
    "B6 the wrong producer named": ({
        "billing": ({**VALID, "consumes": [{"contract": "customers-api", "version": "v1", "module": "orders"}]}, READS),
        "customers": (PRODUCER, {})}, "B6", True),
    "B7 a provided contract with no document": ({
        "customers": (provides(CUSTOMERS, "customers", ("v9",)), {})}, "B7", True),
    "B9 another module's artefacts read without assembling it (D127)": ({
        "billing": (VALID, {"scripts/pack.sh": 'cp "$NSTACK_DIST"/../customers/app pack/\n'}),
        "customers": (CUSTOMERS, {})}, "B9", True),
    "B9 reached from its own artefacts' folder": ({
        "billing": (VALID, {"scripts/pack.sh": 'cp "$NSTACK_DIST/../customers/app" pack/\n'}),
        "customers": (CUSTOMERS, {})}, "B9", True),
    "B9 the project's dist/ reached by a relative path": ({
        "billing": (VALID, {"scripts/pack.sh": "cp ../../../dist/customers/app pack/\n"}),
        "customers": (CUSTOMERS, {})}, "B9", True),
    "B2 still seen on a line that reads declared artefacts": ({
        "billing": ({**VALID, "assembles": ["customers"]},
                    {"scripts/pack.sh": 'cp "$NSTACK_DIST/../customers/app" ../../customers/src/secret.py .\n'}),
        "customers": (CUSTOMERS, {})}, "B2", True),
    "B8 a consumer of a deprecated module (D52)": ({
        "billing": (consumes(VALID, "customers"), READS),
        "customers": (degrade(PRODUCER, module__lifecycle="deprecated",
                              module__deprecation={"removal_date": LATER}), {})}, "B8", False),
}


@pytest.mark.parametrize(("modules_map", "rule", "fails"), BOUNDARY_CASES.values(), ids=BOUNDARY_CASES.keys())
def test_boundaries(tmp_path, capsys, modules_map, rule, fails):
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2")
    for name, (manifest, sources) in modules_map.items():
        write_module(tmp_path, name, manifest, sources)
    code = boundaries.run(tmp_path)
    expect(code, capsys.readouterr().out, rule, fails)


READS_BOTH = {"src/client.py": 'A = "contracts/customers-api/v1/x"\nB = "contracts/customers-api/v2/x"\n'}


@pytest.mark.parametrize(("producer", "consumer", "sources"), [
    (("v1", "v2"), ("v1",), READS),         # 1. the producer declares v2, and goes on writing v1
    (("v1", "v2"), ("v1", "v2"), READS_BOTH),  # 2. the consumer declares v2 beside v1, and reads both
    (("v2",), ("v2",), {"src/client.py": 'B = "contracts/customers-api/v2/x"\n'})],  # 3. after the writing, v1 removed
    ids=["the producer declares first", "the consumer reads both", "v1 removed at the end"])
def test_a_new_version_across_two_modules_has_an_order_each_step_passes(tmp_path, capsys, producer, consumer, sources):
    """#318: 03-contracts.md §4 names this order; nothing asks both manifests in one pull request."""
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2")
    billing = {**VALID, "consumes": [{"contract": "customers-api", "version": version, "module": "customers"}
                                     for version in consumer]}
    write_module(tmp_path, "billing", billing, sources)
    write_module(tmp_path, "customers", provides(CUSTOMERS, "customers", producer))
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ['"""Its functions, read from invoices.py and run here."""\n',
                                  "# the fixtures come from invoices.json\n",
                                  'Q = "SELECT * FROM invoices.items"\n',
                                  'Q = "SELECT * FROM invoices.invoices_old"\n'])
def test_a_table_s_name_followed_by_a_dot_and_a_word_is_not_that_table(tmp_path, capsys, line):
    """B5: `invoices.py` is a file, `invoices.items` a table of the schema `invoices`; neither is the
    table `invoices` another module owns."""
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/run.py": line})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ['SQL = "SELECT * FROM invoices.invoices"\n',
                                  'SQL = "SELECT * FROM invoices.invoices WHERE paid"\n'])
def test_another_module_s_table_is_seen_in_a_schema_of_its_own_name(tmp_path, capsys, line):
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/run.py": line})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


@pytest.mark.parametrize("line", ['SQL = "SELECT * FROM invoices."\n', 'SQL = "DELETE FROM invoices;"\n'])
def test_another_module_s_table_is_still_seen_before_a_full_stop(tmp_path, capsys, line):
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/run.py": line})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


@pytest.mark.parametrize("table", ["public.invoices", '"public"."invoices"', "[public].[invoices]", "`public`.`invoices`",
                                   'public."invoices"', "PUBLIC.Invoices",
                                   r'\"public\".\"invoices\"'])
def test_a_table_declared_with_its_schema_is_seen_however_it_is_quoted(tmp_path, capsys, table):
    """D414, #788: the owner says which schema; the reader's text alone cannot."""
    write_module(tmp_path, "billing", degrade(data={"owns": ["public.invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/run.sql": f"SELECT * FROM {table} WHERE paid;\n"})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


@pytest.mark.parametrize("line", ['Q = "SELECT * FROM stripe.invoices"\n', 'Q = "SELECT * FROM public.invoices_old"\n',
                                  'Q = """SELECT * FROM "public"."lines" """\n', 'Q = "JOIN o.invoices i"\n',
                                  "yield from self.invoices()\n", 'Q = "SELECT * FROM publicXinvoices"\n',
                                  "from public.invoices import total\n"])
def test_a_table_declared_with_its_schema_is_no_other_schema_s(tmp_path, capsys, line):
    write_module(tmp_path, "billing", degrade(data={"owns": ["public.invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/run.py": line})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ["from invoices import total\n", "    from  invoices  import (total)\n",
                                  "from invoices\timport total\n"])
def test_a_python_import_is_not_a_table_of_the_same_name(tmp_path, capsys, line):
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/run.py": line})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ["ALTER TABLE invoices IMPORT TABLESPACE;\n", "SELECT * FROM invoices important;\n",
                                  'String q = "SELECT * FROM \\"invoices\\"";\n'])
def test_a_query_that_only_looks_like_an_import_or_escapes_its_quotes_is_seen(tmp_path, capsys, line):
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/Run.java": line})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


def test_a_query_beside_an_import_of_the_same_name_is_still_seen(tmp_path, capsys):
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"], "shared": []}))
    write_module(tmp_path, "customers", CUSTOMERS,
                 {"src/run.py": 'from invoices import total\nQ = """\nSELECT * FROM invoices\nimport"""\n'})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


JS_IMPORTS = ['import { EventEmitter } from "events";\n', "import * as e from 'events'\n", "export * from 'events';\n",
              'import {\n  once,\n  on,\n} from "events";\n', 'import type { E } from "events/types";\n',
              'import def, { on as $on } from "events";\n', 'const first = 1;\n  import { on } from "events";\n',
              'import {\n  on, // the listener\n  /* once only */ once,\n} from "events";\n',
              'import * as events\n  from "events";\n', 'import def,\n  { on }\n  from "events";\n',
              'import{on}from"events";\n', 'import type from "events";\n', 'export * as e from "events";\n',
              'export type { E } from "events";\n', 'import defer * as e from "events";\n']


@pytest.mark.parametrize("line", JS_IMPORTS)
@pytest.mark.parametrize("name", ["src/app.ts", "src/app.mjs", "src/App.vue"])
def test_a_javascript_import_is_not_a_table_of_the_same_name(tmp_path, capsys, name, line):
    """D421 (#809): a package or a Node built-in, `events`, was read as another module's table."""
    write_module(tmp_path, "audit", degrade(data={"owns": ["events"]}))
    write_module(tmp_path, "customers", CUSTOMERS, {name: line})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ["const q = 'SELECT * FROM \"events\"';\n", 'export const q = `SELECT * FROM "events"`;\n',
                                  'export const q =\n  `select id\n  from "events"`;\n',
                                  'import { on } from "events";\nconst q = `SELECT * FROM events`;\n',
                                  'import sql from "./sql";\nexport default sql`SELECT * FROM "events"`;\n',
                                  'export class A {\n q = `SELECT * FROM "events"`\n}\nexport { a } from "y"\n',
                                  'import "./setup"\nconst q = sql`\n  SELECT * FROM "events"`\n',
                                  'const q = `SELECT\n  export, total\n  FROM "events"`;\n',
                                  'const q = `select\n  export, total\n  from "events"`;\n',
                                  'const q = `select id,\n  import\nfrom "events"`;\n',
                                  'const q = `SELECT\n  import total\n  FROM "events"`;\n',
                                  'const q = `select\n  import as i, total\n  from "events"`;\n',
                                  'const q = `select\n  export total\n  from "events"`;\n'])
def test_a_query_in_a_javascript_file_is_still_seen_beside_its_imports(tmp_path, capsys, line):
    write_module(tmp_path, "audit", degrade(data={"owns": ["events"]}))
    write_module(tmp_path, "customers", CUSTOMERS, {"src/app.ts": line})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


def test_the_words_of_an_import_in_another_language_s_file_are_no_exemption(tmp_path, capsys):
    write_module(tmp_path, "audit", degrade(data={"owns": ["events"]}))
    write_module(tmp_path, "customers", CUSTOMERS, {"load.sql": 'EXPORT rows FROM "events";\n'})
    expect(boundaries.run(tmp_path), capsys.readouterr().out, "B5", True)


def test_the_refusal_of_a_table_read_says_what_to_do_and_no_manifest_promises_an_exception(tmp_path, capsys):
    """D420: the template offered `data.shared`, "any exception requires a named ADR", which nothing read."""
    write_module(tmp_path, "billing", degrade(data={"owns": ["invoices"]}))
    write_module(tmp_path, "customers", degrade(CUSTOMERS, data={"owns": [], "shared": ["invoices"]}),
                 {"src/query.py": 'SQL = "SELECT * FROM invoices"\n'})
    code, said = boundaries.run(tmp_path), capsys.readouterr().out
    expect(code, said, "B5", True)
    assert "Action: read it through a contract 'billing' provides" in said
    assert "or reword the line if it names no table" in said
    for template in (Path(boundaries.__file__).parents[1] / "templates").glob("*/MANIFEST.yaml"):
        assert "shared:" not in template.read_text(encoding="utf-8"), template


@pytest.mark.parametrize("line", ["import platform\n", "import platform as host\n",
                                  "from platform import release\n", "  import json, logging\n"])
def test_a_python_import_of_the_standard_library_is_not_a_module_of_the_same_name(tmp_path, capsys, line):
    """D258: a project's module `platform` (or `json`, `logging`) and a Python script that imports the
    standard library's: Python's own module, not that module's code."""
    for name in ("platform", "json"):
        write_module(tmp_path, name, degrade(CUSTOMERS, module__name=name))
    write_module(tmp_path, "shell", VALID, {"scripts/speed.py": line})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("path, line", [
    ("ui/host.ts", "import platform from 'os';\n"),
    ("ui/host.js", "import platform, { arch } from 'os';\n"),
    ("ui/host.tsx", "import platform = require('os');\n"),
    ("ui/host.jsx", "  import platform from \"node:os\"\n"),
    ("cmd/host.go", "import platform \"os\"\n")])
def test_a_javascript_import_is_judged_on_its_specifier_not_its_binding(tmp_path, capsys, path, line):
    """D260: in JavaScript, TypeScript or Go, the word after `import` is the local name the file gives
    what it imports; the module is the quoted specifier."""
    write_module(tmp_path, "platform", degrade(CUSTOMERS, module__name="platform"))
    write_module(tmp_path, "shell", VALID, {path: line})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ["import host from 'platform';\n", "import platform from '@acme/platform/api';\n"])
def test_a_javascript_specifier_naming_a_module_is_still_its_code(tmp_path, capsys, line):
    """D260's neighbour: the specifier still names the module's package."""
    write_module(tmp_path, "platform", degrade(CUSTOMERS, module__name="platform"))
    write_module(tmp_path, "shell", VALID, {"ui/host.ts": line})
    assert boundaries.run(tmp_path) == 1
    assert "references the code of 'platform'" in capsys.readouterr().out


def test_a_consumer_ahead_of_its_producer_is_told_the_order(tmp_path, capsys):
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2")
    write_module(tmp_path, "billing", consumes(VALID, "customers", "v2"), {"src/c.py": 'B = "contracts/customers-api/v2/x"\n'})
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 1
    assert "have its producer declare it first" in capsys.readouterr().out
    page = (Path(__file__).resolve().parents[2] / "skeleton/.nstack/handbook/03-contracts.md").read_text(encoding="utf-8")
    assert "**Declaring a version is not writing it.**" in page


def test_a_cycle_through_contracts_is_a_cycle(tmp_path, capsys):
    """D37: the contracts are the only dependency allowed, so B3 reads them."""
    write_contract(tmp_path, "customers-api/v1", "billing-api/v1")
    billing = consumes(provides(VALID, "billing"), "customers")
    customers = consumes(PRODUCER, "billing")
    write_module(tmp_path, "billing", billing, {"src/c.py": 'P = "contracts/customers-api/v1"\n'})
    write_module(tmp_path, "customers", customers, {"src/c.py": 'P = "contracts/billing-api/v1"\n'})
    assert boundaries.run(tmp_path) == 1
    assert "[B3] billing → customers → billing" in capsys.readouterr().out


def test_a_contract_outside_every_module_folder(tmp_path, capsys):
    """D39: nothing would compare its versions — V1 runs for the module holding a contract."""
    (tmp_path / "schemas" / "customers-api" / "v1").mkdir(parents=True)
    (tmp_path / "schemas" / "customers-api" / "v1" / "openapi.yaml").write_text("x\n", encoding="utf-8")
    producer = {**CUSTOMERS, "provides": [{"contract": "customers-api", "version": "v1",
                                           "path": "schemas/customers-api/v1"}]}
    write_module(tmp_path, "customers", producer)
    assert boundaries.run(tmp_path) == 1
    assert "[B7] customers" in capsys.readouterr().out


NOT_ANOTHER_MODULE = {
    "a submodule of its own named like another module": "from billing import customers\n",
    "a local file named like another module": 'import { list } from "./customers";\n',
    "a sentence naming the other module": "# Never reads customers directly: from `customers`, only the contract.\n",
    "a word that starts like another module": "from billing.customersupport import ticket\n",
    "a string naming another module's folder": 'assert not [p for p in sys.path if "modules/customers" in p]\n',
    "a subpackage of its own named like another module": "from billing.customers.models import Customer\n",
    "a relative import of its own": "from ..customers.models import Customer\n",
    "a local folder named like another module": 'import { list } from "./lib/customers/list";\n',
    "an alias of its own source root": 'import { list } from "@/customers/list";\n',
    "a Go package of its own": 'import "example.com/billing/customers/store"\n',
    "a file named like another module": 'DATA = open("../customers.csv")\n',
}


def test_an_own_folder_named_like_another_module(tmp_path, capsys):
    """D41: `../customers/view` from the module's own src/ui/ is its own src/customers/."""
    write_module(tmp_path, "billing", VALID, {"src/ui/page.ts": 'import { view } from "../customers/view";\n',
                                              "src/customers/view.ts": "export const view = 1;\n"})
    write_module(tmp_path, "customers", CUSTOMERS)
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


def test_a_contract_stored_in_its_producer_folder(tmp_path, capsys):
    """D41: reading the contract where its producer keeps it is a contract read, not its code."""
    document = tmp_path / "modules" / "customers" / "contracts" / "customers-api" / "v1" / "openapi.yaml"
    producer = {**CUSTOMERS, "provides": [{"contract": "customers-api", "version": "v1",
                                           "path": "modules/customers/contracts/customers-api/v1"}]}
    write_module(tmp_path, "customers", producer)
    document.parent.mkdir(parents=True)
    document.write_text("x\n", encoding="utf-8")
    write_module(tmp_path, "billing", consumes(VALID, "customers"),
                 {"src/c.py": 'SPEC = "../../modules/customers/contracts/customers-api/v1/openapi.yaml"\n'})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", NOT_ANOTHER_MODULE.values(), ids=NOT_ANOTHER_MODULE.keys())
def test_boundaries_no_false_positive(tmp_path, capsys, line):
    write_module(tmp_path, "billing", VALID, {"src/app.py": line})
    write_module(tmp_path, "customers", CUSTOMERS)
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("line", ['echo \'{"event":"customers-api","host":"h"}\'\n',
                                  "//! It says what happens — `customers-api`, then\n",
                                  'EVENTS = ("customers-api", "v2-ready")\n'])
def test_a_contract_s_bare_name_alone_is_no_undeclared_read(tmp_path, capsys, line):
    """D259: a word that happens to be a contract's name — an event's, a label's — reads nothing."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", VALID, {"src/app.sh": line})
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("name, line", [("src/lib.rs", "/// the same shape as customers-api/v1's\n"),
                                        ("src/lib.rs", "    //! see contracts/customers-api/v1/openapi.yaml\n"),
                                        ("src/app.ts", "  // customers-api/v1 is read elsewhere\n"),
                                        ("src/app.ts", "/* customers-api/v1\n"),
                                        ("src/app.ts", "/**\n   * customers-api/v1, then\n   */\n"),
                                        ("src/app.ts", "/* customers-api/v1 */\n"),
                                        ("scripts/run.sh", "# customers-api/v1\n"),
                                        ("config.yaml", "  # customers-api/v1 is read by the producer\n"),
                                        ("src/app.py", "    # customers-api/v1 is the other module's\n"),
                                        ("src/app.rb", "# customers-api/v1\n")])
def test_a_comment_naming_a_contract_reads_nothing(tmp_path, capsys, name, line):
    """D302, #558: a line that is a comment is prose — B1 reads nothing in it."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", VALID, {name: line})
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("name, line", [("src/app.ts", 'const SPEC = "customers-api/v1"; // its read\n'),
                                        ("src/app.py", 'SPEC = "customers-api/v1"  # its read\n'),
                                        ("src/App.php", '#[Uses("customers-api/v1")]\n'),
                                        ("src/app.ts", "const area = w * load('customers-api/v1')\n"),
                                        ("src/app.kt", "val size = base\n    * load(\"customers-api/v1\")\n"),
                                        ("src/app.ts", "/* why */ load('customers-api/v1')\n"),
                                        ("src/app.ts", "/* a\n b */ load('customers-api/v1')\n"),
                                        ("src/app.json", '{"#": "customers-api/v1"}\n')])
def test_code_beside_a_comment_or_a_file_of_no_known_language_still_reads(tmp_path, capsys, name, line):
    """D302: only a line that is a comment from its first character on, in a language B1 knows."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", VALID, {name: line})
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 1
    assert "[B1]" in capsys.readouterr().out


@pytest.mark.parametrize("line", ['SPEC = ROOT / "contracts" / "customers-api" / "openapi.yaml"\n',
                                  'SPEC = join("customers-api", "v1", "openapi.yaml")\n'])
def test_a_contract_s_path_written_in_pieces_is_still_a_read(tmp_path, capsys, line):
    """D259: the quoted name beside a quoted `contracts` or version is the path, written in pieces."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", VALID, {"src/app.py": line})
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 1
    assert "[B1]" in capsys.readouterr().out


def test_a_declared_contract_named_alone_is_read(tmp_path, capsys):
    """D259: for a contract the module does consume, its name alone is its read — B4 stays quiet."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", consumes(VALID, "customers"), {"src/app.py": 'API = "customers-api"\n'})
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 0
    output = capsys.readouterr().out
    assert "[B4]" not in output and "billing → customers (contract customers-api)" in output, output


def test_a_consumer_of_a_live_module_is_not_reported(tmp_path, capsys):
    """D52: B8 names the consumers of a deprecated module, and only those."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", consumes(VALID, "customers"), READS)
    write_module(tmp_path, "customers", PRODUCER)
    assert boundaries.run(tmp_path) == 0
    assert "[B8]" not in capsys.readouterr().out


MALFORMED = {
    "a contract as a list": {"consumes": [{"contract": ["a"], "version": "v1", "module": "customers"}]},
    "a table as a mapping": {"data": {"owns": [{"table": "invoices"}], "shared": []}},
    "a table as a number": {"data": {"owns": [2024], "shared": []}},
    "a code name as a number": {"module": {**VALID["module"], "code_name": 42}},
    "a module name as a number": {"module": {**VALID["module"], "name": 2024}},
}


@pytest.mark.parametrize("change", MALFORMED.values(), ids=MALFORMED.keys())
def test_a_malformed_manifest_is_reported_not_crashed_on(tmp_path, capsys, change):
    """D40: M2 names the field; boundaries reads around it, with no traceback (D8)."""
    write_contract(tmp_path, "customers-api/v1")
    write_module(tmp_path, "billing", {**VALID, **change}, {"src/app.py": 'P = "customers-api"\n'})
    write_module(tmp_path, "customers", PRODUCER)
    boundaries.run(tmp_path)
    assert manifests.run(tmp_path) == 1
    assert "[M2] billing" in capsys.readouterr().out


def test_no_git_on_the_path(tmp_path, capsys, monkeypatch):
    """D40: a module's files are still read — as outside a repository."""
    write_module(tmp_path, "billing", degrade(commands={}), {"src/app.py": "x\n"})
    monkeypatch.setenv("PATH", "")
    assert manifests.run(tmp_path) == 1
    assert "[M7] billing" in capsys.readouterr().out


def test_boundaries_unreadable_manifest_without_traceback(tmp_path, capsys):
    write_module(tmp_path, "billing")
    write_module(tmp_path, "customers", "- a\n- list\n")
    write_module(tmp_path, "inventory", degrade(module__name="inventory", consumes="customers"))
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


def write_skills(root: Path, mapping) -> None:
    (root / ".nstack" / "playbooks").mkdir(parents=True)
    (root / ".nstack" / "playbooks" / "tests.md").write_text("# Tests\n", encoding="utf-8")
    text = mapping if isinstance(mapping, str) else yaml.safe_dump(mapping, allow_unicode=True)
    (root / ".nstack" / "skills.yaml").write_text(text, encoding="utf-8")


TESTS = {"source": ".nstack/playbooks/tests.md", "description": "Test strategy."}
SKILL_CASES = {
    "S2 source not found": {"skills": {"tests": TESTS, "missing": {**TESTS, "source": ".nstack/playbooks/absent.md"}}},
    "S2 empty description": {"skills": {"tests": {**TESTS, "description": ""}}},
    "S2 mapping as a list (D8)": "- tests\n",
    "S2 entry as text (D8)": {"skills": {"tests": ".nstack/playbooks/tests.md"}},
}


@pytest.mark.parametrize("mapping", SKILL_CASES.values(), ids=SKILL_CASES.keys())
def test_skills(tmp_path, capsys, mapping):
    write_skills(tmp_path, mapping)
    code = skills.run(tmp_path, check_only=True)
    expect(code, capsys.readouterr().out, "S2", True)


def repository(root: Path, files: dict[str, int]) -> str:
    """Git repository with two commits; returns the base. Files carry n lines."""
    env = {**os.environ, "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
           "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=root, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("init", "-q", "--initial-branch=main")
    (root / "README.md").write_text("base\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    for path, lines in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("line\n" * lines, encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "change")
    return base


A_MODULE = {"modules/a/MANIFEST.yaml": 1, "modules/a/x.txt": 1}
TWO_MODULES = {**A_MODULE, "modules/b/MANIFEST.yaml": 1, "modules/b/y.txt": 1}
PR_CASES = {
    "P1 two modules": (TWO_MODULES, {}, "FAIL [P1]", 1),
    "P1 cross-module label": (TWO_MODULES, {"PR_LABELS": "cross-module"}, "WARNING [P1]", 0),
    "P1 another module's description changes no module": (
        {**A_MODULE, "modules/b/MANIFEST.yaml": 1, "modules/b/README.md": 1}, {}, "Modules touched : 1", 0),
    "P1 contracts/ is a module (D34)": (
        {**A_MODULE, "contracts/MANIFEST.yaml": 1, "contracts/a-api/v1/schema.json": 1}, {}, "FAIL [P1]", 1),
    "P2 over budget": ({"modules/a/x.txt": 3}, {"MAX_LINES": "1"}, "WARNING [P2] Over the review budget.", 0),
    "P2 an empty budget is the default (D40)": ({"modules/a/x.txt": 3}, {"MAX_LINES": ""}, "3/400 lines", 0),
    "P2 a budget that is no number (D40)": ({"modules/a/x.txt": 3}, {"MAX_FILES": "many"},
                                            "FAIL [pr-scope] MAX_FILES in the environment: 'many' is not a whole number above 0", 1),
}


@pytest.mark.parametrize(("files", "variables", "expected", "expected_code"), PR_CASES.values(), ids=PR_CASES.keys())
def test_pr_scope(tmp_path, capfd, monkeypatch, files, variables, expected, expected_code):
    base = repository(tmp_path, files)
    monkeypatch.delenv("PR_LABELS", raising=False)
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    code = cli.main(["pr-scope", "--root", str(tmp_path), "--base", base])
    output = capfd.readouterr().out
    assert expected in output, output
    assert code == expected_code, output


def test_pr_scope_on_an_unknown_base(tmp_path, capsys):
    """D40: a check that cannot read its base refuses, as compat and modules do."""
    repository(tmp_path, A_MODULE)
    assert cli.main(["pr-scope", "--root", str(tmp_path), "--base", "nope"]) == 1
    assert "FAIL [pr-scope] base 'nope' not found" in capsys.readouterr().out


def test_modules_changed_since(tmp_path, capsys):
    """One list of modules for CI: every folder holding a manifest, contracts/ included (D34)."""
    base = repository(tmp_path, {**A_MODULE, "contracts/MANIFEST.yaml": 1, "docs/notes.md": 1})
    assert cli.main(["modules", "--root", str(tmp_path), "--changed-since", base, "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == [{"name": "a", "folder": "modules/a"},
                                                   {"name": "contracts", "folder": "contracts"}]
    assert cli.main(["modules", "--root", str(tmp_path), "--changed-since", "nope"]) == 1
    assert "FAIL [modules] base 'nope' not found" in capsys.readouterr().out


def moved(root: Path, *commands: list[str]) -> str:
    """A base holding modules a and b, then one commit running `commands`; returns the base."""
    repository(root, TWO_MODULES)
    env = {**os.environ, "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
           "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
    for command in commands:
        subprocess.run(command, cwd=root, env=env, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "change"], cwd=root, env=env, check=True)
    return base


def test_a_file_moved_between_modules_touches_both(tmp_path, capsys):
    """D38: git reports a rename under its new name only; the module it left changed too."""
    base = moved(tmp_path, ["git", "mv", "modules/a/x.txt", "modules/b/x.txt"])
    assert cli.main(["modules", "--root", str(tmp_path), "--changed-since", base, "--json"]) == 0
    assert [m["name"] for m in json.loads(capsys.readouterr().out)] == ["a", "b"]
    assert cli.main(["pr-scope", "--root", str(tmp_path), "--base", base]) == 1
    assert "FAIL [P1]" in capsys.readouterr().out


def test_a_file_named_in_any_script_is_seen(tmp_path, capsys):
    """D38: git quotes a non-ASCII name unless told otherwise; the module still changed."""
    base = moved(tmp_path, ["sh", "-c", "printf 'x' > 'modules/a/r\u00e9ponse.json' && git add -A"])
    assert cli.main(["modules", "--root", str(tmp_path), "--changed-since", base, "--json"]) == 0
    assert [m["name"] for m in json.loads(capsys.readouterr().out)] == ["a"]


OWNERS = {
    "team": ("acme/billing", True),
    "user": ("alice", True),
    "user with hyphens": ("a-l-i-c-e", True),
    "user of 39 characters": ("a" * 39, True),
    "leading hyphen": ("-alice", False),
    "trailing hyphen": ("alice-", False),
    "double hyphen": ("al--ice", False),
    "user of 40 characters": ("a" * 40, False),
    "team without a name": ("acme/", False),
    "space": ("bad owner", False),
}


@pytest.mark.parametrize(("owner", "accepted"), OWNERS.values(), ids=OWNERS.keys())
def test_new_module_owner(tmp_path, capsys, owner, accepted):
    """A team, or a user when the project has no organisation (PDR-0001, clarification)."""
    code = cli.main(["new-module", "--root", str(tmp_path), "--", "demo", owner, "standard"])
    output = capsys.readouterr().out
    assert code == (0 if accepted else 1), output
    assert accepted or f"FAIL [new-module] invalid owner '{owner}'" in output


# --- H: what a shared repository must not carry -----------------------------------------
# The offending paths are assembled at run time on purpose: written literally, they would
# be findings of H1 in this very file. The rule has no allowlist, and no file escapes it.
REFUSED = {
    "home of a named user": "/" + "home/alice/workspace/notes.md",
    "macOS home": "/" + "Users/alice/workspace/notes.md",
    "Windows home": "C:" + "\\Users\\alice\\workspace\\notes.md",
    "tilde on a real folder": "~/" + "Downloads/napkinstack-agent.private-key.pem",
}
ACCEPTED = {
    "dot-directory": "~/.config/napkinstack/settings.json",
    "placeholder": "~/<workspace>/project",
    "tilde alone": "the home directory, ~/, is where it lands",
    "a variable": "$HOME/workspace/project",
    "macOS per-user Library": "~/Library/Application Support/Example/Sessions/",
}


def tracked(root: Path, files: dict[str, str]) -> None:
    """A git repository whose tracked files carry the given contents."""
    env = {**os.environ, "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
           "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
    subprocess.run(["git", "init", "-q", "--initial-branch=main"], cwd=root, check=True)
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "files"], cwd=root, env=env, check=True)


@pytest.mark.parametrize("path", REFUSED.values(), ids=REFUSED.keys())
def test_hygiene(tmp_path, capsys, path):
    tracked(tmp_path, {"docs/runbook.md": f"Run it from {path}, then commit.\n"})
    code = hygiene.run(tmp_path)
    output = capsys.readouterr().out
    expect(code, output, "H1", True)
    assert "docs/runbook.md:1" in output, output


SAME_EVERYWHERE = {
    "a container image's working directory": ("Dockerfile", "WORKDIR /" + "home/node/app\n"),
    "a development container's user": (".devcontainer/devcontainer.json", '{"remoteUser": "vscode", "mounts": ["/' + 'home/vscode/.cache"]}\n'),
    "a composed service": ("compose.yaml", "services:\n  app:\n    working_dir: /" + "home/node/app\n"),
    "a CI runner's workspace, in prose": ("docs/ci.md", "The runner clones into /" + "home/runner/work, every time.\n"),
    "a tilde inside an address": ("docs/links.md", "See https://example.org/~" + "/docs for the manual.\n"),
}


@pytest.mark.parametrize(("name", "text"), SAME_EVERYWHERE.values(), ids=SAME_EVERYWHERE.keys())
def test_hygiene_accepts_an_image_or_a_runner(tmp_path, capsys, name, text):
    """D41: an image's home is the same on every machine; only one person's machine is refused."""
    tracked(tmp_path, {name: text})
    assert hygiene.run(tmp_path) == 0, capsys.readouterr().out


def test_hygiene_accepts_what_is_true_on_every_machine(tmp_path, capsys):
    tracked(tmp_path, {f"docs/{number}.md": f"{text}\n" for number, text in
                       enumerate(ACCEPTED.values())})
    assert hygiene.run(tmp_path) == 0, capsys.readouterr().out


def test_hygiene_reads_only_tracked_files(tmp_path, capsys):
    tracked(tmp_path, {"docs/runbook.md": "nothing here\n"})
    (tmp_path / "scratch.md").write_text(f"{REFUSED['macOS home']}\n", encoding="utf-8")
    assert hygiene.run(tmp_path) == 0
    # D102: what is not read is said — a check passed before `git add` is not one passed on the commit.
    assert "1 file(s) not yet added to git, not read" in capsys.readouterr().out


def test_hygiene_outside_a_git_repository(tmp_path, capsys):
    assert hygiene.run(tmp_path) == 0
    assert "not applicable" in capsys.readouterr().out


def test_hygiene_ignores_a_binary_file(tmp_path, capsys):
    tracked(tmp_path, {"docs/runbook.md": "nothing here\n"})
    (tmp_path / "logo.bin").write_bytes(b"\x00\x01\xff" + REFUSED["macOS home"].encode())
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    assert hygiene.run(tmp_path) == 0, capsys.readouterr().out


def test_hygiene_leaves_the_generator_its_own_file(tmp_path, capsys):
    """Copier writes .copier-answers.yml and forbids editing it by hand (ADR-0001)."""
    source = "_src_path: " + "/" + "home/alice/napkinstack-os\n"
    tracked(tmp_path, {".copier-answers.yml": source, "docs/answers.md": source})
    code = hygiene.run(tmp_path)
    output = capsys.readouterr().out
    expect(code, output, "H1", True)
    assert ".copier-answers.yml" not in output, output
    assert "docs/answers.md:1" in output, output


class _Repository:
    """A forge answering the repository object alone, as `doctor` reads it for G14 to G16."""

    def __init__(self, fields: dict) -> None:
        self.fields = fields

    def get(self, path: str, missing: bool = False):
        assert path == "", path
        return self.fields


@pytest.mark.parametrize("rule", ["G14", "G15", "G16", "G19"])
def test_a_merge_setting_absent_from_the_answer_is_not_verified_never_a_gap(rule):
    """`_merges` says absent means a degraded read, never a setting that is off. It held only
    when every field was absent: one field present was enough to turn the others into gaps."""
    from napkinstack import doctor

    with pytest.raises(doctor.NotVerified):
        doctor.CHECKS[rule](_Repository({"visibility": "public", "allow_update_branch": True,
                                         **({} if rule == "G14" else {"allow_auto_merge": True})}))


def test_g19_a_default_branch_the_workflows_do_not_watch_is_a_gap():
    """Measured on 2026-10-15 on a contributor's project: its default branch was `master`, the
    workflows watch `main`, and seven direct pushes triggered no record at all (PDR-0006)."""
    from napkinstack import doctor

    assert doctor.CHECKS["G19"](_Repository({"default_branch": "main"})) is True
    assert doctor.CHECKS["G19"](_Repository({"default_branch": "master"})) is False


def test_a_module_assembling_another_reads_its_artefacts(tmp_path, capsys):
    """D127: the artefacts another module's release made are read once it is declared assembled."""
    pack = {"scripts/pack.sh": 'cp "$NSTACK_DIST/../customers/app" "$NSTACK_DIST/"\n'}
    write_module(tmp_path, "billing", {**VALID, "assembles": ["customers"]}, pack)
    write_module(tmp_path, "customers", CUSTOMERS)
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out


def test_modules_assembling_each_other_are_refused(tmp_path, capsys):
    """D127: a release that waits for itself never ends."""
    write_module(tmp_path, "billing", {**VALID, "assembles": ["customers"]})
    write_module(tmp_path, "customers", {**CUSTOMERS, "assembles": ["billing"]})
    assert manifests.run(tmp_path) == 1
    assert "[M11]" in capsys.readouterr().out


@pytest.mark.parametrize("line", [
    'cp "$NSTACK_DIST"/../customers/app out/',
    "copy %NSTACK_DIST%\\..\\customers\\app out\\",
    "cp $(NSTACK_DIST)/../customers/app out/",
    "cp ${NSTACK_DIST}/../customers/app out/",
    "Copy-Item $env:NSTACK_DIST\\..\\customers\\app out",
])
def test_artefacts_read_as_each_shell_writes_the_variable(tmp_path, capsys, line):
    """D127: declared, the read passes whatever the shell; undeclared, B9 refuses it."""
    write_module(tmp_path, "customers", CUSTOMERS)
    write_module(tmp_path, "billing", {**VALID, "assembles": ["customers"]}, {"scripts/pack": line + "\n"})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out
    capsys.readouterr()
    (tmp_path / "modules" / "billing" / "MANIFEST.yaml").write_text(yaml.safe_dump(VALID), encoding="utf-8")
    assert boundaries.run(tmp_path) == 1 and "[B9]" in capsys.readouterr().out


def test_a_module_s_own_build_output_is_no_other_module_s_artefacts(tmp_path, capsys):
    """D127: a web module building into its own dist/assets reads nobody's artefacts."""
    write_module(tmp_path, "assets", degrade(module__name="assets", module__owner="acme/assets"))
    write_module(tmp_path, "billing", VALID, {"vite.config.js": "export default { build: { outDir: 'dist/assets' } }\n",
                                              "package.json": '{"files": ["dist/assets/index.js"]}\n'})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


def test_assembles_names_a_module_by_its_folder_as_the_verbs_do(tmp_path, capsys):
    """D127: a module whose name differs from its folder is assembled, and run, by its folder."""
    write_module(tmp_path, "customers", degrade(CUSTOMERS, module__name="customers-engine"))
    write_module(tmp_path, "billing", {**VALID, "assembles": ["customers"]},
                 {"scripts/pack.sh": 'cp "$NSTACK_DIST/../customers/app" .\n'})
    assert manifests.run(tmp_path) == 0, capsys.readouterr().out
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


def test_a_relative_path_is_read_from_the_module_s_folder_too(tmp_path, capsys):
    """D127: a release runs from the module's folder; its script's ../../dist/x lands there."""
    write_module(tmp_path, "customers", CUSTOMERS)
    write_module(tmp_path, "billing", VALID, {"scripts/pack.sh": 'cp ../../dist/customers/app "$NSTACK_DIST"\n'})
    assert boundaries.run(tmp_path) == 1 and "[B9]" in capsys.readouterr().out


def test_a_release_command_in_the_manifest_is_read(tmp_path, capsys):
    """D127: the manifest's commands are where a release command lives."""
    write_module(tmp_path, "customers", CUSTOMERS)
    write_module(tmp_path, "billing", degrade(commands__release='cp "$NSTACK_DIST"/../customers/app .'))
    assert boundaries.run(tmp_path) == 1 and "[B9]" in capsys.readouterr().out


def test_a_dist_inside_the_module_is_its_own(tmp_path, capsys):
    """D127: ../dist/customers from a module's subfolder lands in the module: nobody's artefacts."""
    write_module(tmp_path, "customers", CUSTOMERS)
    write_module(tmp_path, "billing", VALID, {"web/build.sh": "cp app ../dist/customers/\n"})
    assert boundaries.run(tmp_path) == 0, capsys.readouterr().out


def test_a_test_refusing_a_version_never_declared_passes_b1_and_the_next_number_does_not(tmp_path, capsys):
    """03-contracts.md §4 (#337)."""
    write_contract(tmp_path, "customers-api/v1", "customers-api/v2")
    write_module(tmp_path, "customers", provides(CUSTOMERS, "customers", ("v1", "v2")))
    refusing = {**READS, "tests/test_client.py": 'REFUSED = "contracts/customers-api/vnext"\n'}
    write_module(tmp_path, "billing", consumes(VALID, "customers"), refusing)
    assert boundaries.run(tmp_path) == 0
    (tmp_path / "modules/billing/tests/test_client.py").write_text('REFUSED = "contracts/customers-api/v2"\n', encoding="utf-8")
    assert boundaries.run(tmp_path) == 1
    assert "[B1]" in capsys.readouterr().out


def test_pr_scope_leaves_out_what_the_project_declares_generated(tmp_path, capfd, monkeypatch):
    """#497 (D270): a licence notice a tool writes, declared `linguist-generated` in .gitattributes — the
    convention GitHub folds in its diffs — stays out of the review budget, read at HEAD and as GitHub reads
    it: any value but false; `=false` and `-linguist-generated` keep a path counted; a name outside ASCII
    is read unquoted."""
    (tmp_path / ".gitattributes").write_text("modules/a/THIRD-PARTY-NOTICES.html linguist-generated=true\n"
                                             "modules/a/notices-é.html linguist-generated\n"
                                             "modules/a/*.rs linguist-generated=false\n"
                                             "modules/a/*.js linguist-generated=1\n"
                                             "modules/a/*.css -linguist-generated\n", encoding="utf-8")
    base = repository(tmp_path, {"modules/a/MANIFEST.yaml": 1, "modules/a/x.rs": 10, "modules/a/y.css": 5,
                                 "modules/a/THIRD-PARTY-NOTICES.html": 500, "modules/a/notices-é.html": 300,
                                 "modules/a/bundle.js": 200})
    (tmp_path / ".gitattributes").write_text("", encoding="utf-8")  # a working tree's edit is not the commit's
    monkeypatch.delenv("PR_LABELS", raising=False)
    monkeypatch.delenv("MAX_LINES", raising=False)
    monkeypatch.delenv("MAX_FILES", raising=False)
    assert cli.main(["pr-scope", "--root", str(tmp_path), "--base", base]) == 0
    output = capfd.readouterr().out
    assert "Review budget : 16/400 lines, 3/15 files" in output, output
    assert "WARNING [P2]" not in output


def test_p2_s_warning_says_how_generated_output_is_declared(tmp_path, capfd, monkeypatch):
    """D272: an over-budget pull request is told the way out a tool's output has — linguist-generated —
    and where it is written, not only to split or label."""
    base = repository(tmp_path, {"modules/a/MANIFEST.yaml": 1, "modules/a/notices.html": 500})
    monkeypatch.delenv("PR_LABELS", raising=False)
    monkeypatch.delenv("MAX_LINES", raising=False)
    monkeypatch.delenv("MAX_FILES", raising=False)
    cli.main(["pr-scope", "--root", str(tmp_path), "--base", base])
    output = capfd.readouterr().out
    assert "WARNING [P2]" in output and "linguist-generated" in output and "05-workflow.md" in output, output


def _commit(root: Path, message: str, email: str, files: dict[str, str] | None = None) -> None:
    for name, content in (files or {"notes.md": message}).items():
        (root / name).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    env = {**os.environ, "GIT_AUTHOR_NAME": email, "GIT_AUTHOR_EMAIL": email,
           "GIT_COMMITTER_NAME": email, "GIT_COMMITTER_EMAIL": email}
    subprocess.run(["git", "commit", "-q", "--no-verify", "-m", message], cwd=root, env=env, check=True)


@pytest.fixture
def pushing(tmp_path, monkeypatch):
    """A clone pushing to its remote, as pre-commit's pre-push stage runs hygiene (D308): the agent's
    own git configuration names its identity, as nstack agent run writes it."""
    remote, root = tmp_path / "remote.git", tmp_path / "clone"
    subprocess.run(["git", "init", "-q", "--bare", "--initial-branch=main", str(remote)], check=True)
    root.mkdir()
    tracked(root, {".copier-answers.yml": "_commit: v0.35.0\n_src_path: x\n", "notes.md": "x\n"})
    subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=root, check=True)
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=root, check=True)
    subprocess.run(["git", "remote", "set-head", "origin", "main"], cwd=root, check=True)
    subprocess.run(["git", "switch", "-q", "-c", "d1-work"], cwd=root, check=True)
    config = tmp_path / "agent.gitconfig"
    config.write_text("[user]\n\tname = scout[bot]\n\temail = 1+scout[bot]@users.noreply.github.com\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    monkeypatch.setenv("PRE_COMMIT_REMOTE_NAME", "origin")
    monkeypatch.setenv("PRE_COMMIT_LOCAL_BRANCH", "d1-work")
    return root


AGENT = "1+scout[bot]@users.noreply.github.com"


def test_an_agent_s_commit_with_no_session_is_refused_at_its_push(pushing, capsys):
    """D308: a merge an agent made with git merge --no-edit names no session; the commit-msg hook of a
    branch older than that rule let it through, and T2 said it only after the push."""
    _commit(pushing, "Work\n\nAgent-Session: s-1", AGENT)
    _commit(pushing, "Merge branch 'main' into d1-work", AGENT)
    _commit(pushing, "A person's commit, no session", "person@example.com")
    code = hygiene.run(pushing)
    output = capsys.readouterr().out
    assert code == 1, output
    assert "[H2]" in output and "Merge branch 'main' into d1-work" in output, output
    assert "1 commit(s) of agent scout" in output, "the person's commit and the named one are not the agent's to fix"
    assert "A person's commit" not in output and " Work\n" not in output, output


def test_an_agent_s_session_named_passes_and_a_person_s_push_is_not_asked(pushing, capsys, monkeypatch):
    _commit(pushing, "Work\n\nAgent-Session: s-1", AGENT)
    assert hygiene.run(pushing) == 0, capsys.readouterr().out
    _commit(pushing, "Merge, no session", AGENT)
    monkeypatch.delenv("NSTACK_AGENT")
    assert hygiene.run(pushing) == 0, "a person's push: their commits owe no session"
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    monkeypatch.delenv("PRE_COMMIT_REMOTE_NAME")
    assert hygiene.run(pushing) == 0, "nstack hygiene in CI or by hand: not a push"
    capsys.readouterr()


def test_a_commit_the_remote_holds_is_not_the_push_s(pushing, capsys):
    _commit(pushing, "Old merge, no session", AGENT)
    subprocess.run(["git", "push", "-q", "origin", "d1-work"], cwd=pushing, check=True)
    assert hygiene.run(pushing) == 0, capsys.readouterr().out


def test_a_branch_behind_the_default_branch_s_version_is_warned_never_refused(pushing, capsys):
    """D308: a branch made before an update keeps the hooks of the version it records."""
    subprocess.run(["git", "switch", "-q", "main"], cwd=pushing, check=True)
    _commit(pushing, "NapkinStack v0.35.0 -> v0.35.3", "person@example.com",
            {".copier-answers.yml": "_commit: v0.35.3\n_src_path: x\n"})
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=pushing, check=True)
    subprocess.run(["git", "switch", "-q", "d1-work"], cwd=pushing, check=True)
    code = hygiene.run(pushing)
    output = capsys.readouterr().out
    assert code == 0, output
    assert "WARNING [H3]" in output and "v0.35.0" in output and "v0.35.3" in output, output
    assert "git merge origin/main" in output, output
    subprocess.run(["git", "merge", "-q", "--no-edit", "origin/main"], cwd=pushing, check=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "p", "GIT_AUTHOR_EMAIL": "p@example.com",
                        "GIT_COMMITTER_NAME": "p", "GIT_COMMITTER_EMAIL": "p@example.com"})
    hygiene.run(pushing)
    assert "[H3]" not in capsys.readouterr().out


def test_a_squash_the_forge_holds_is_not_the_agent_s_push(pushing, capsys, monkeypatch):
    """D308: nstack claim branches from refs/nstack-remote/base, fetched past a stale origin/main; the
    forge's squash of the agent's work — authored by it, committed by the forge — is not its push."""
    remote = pushing.parent / "remote.git"
    other = pushing.parent / "other"
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
    (other / "notes.md").write_text("squashed\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=other, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "Squash of #12 (#12)\n\nAgent-Session: s-0\n\nCo-authored-by: x <x@example.com>"],
                   cwd=other, check=True, env={**os.environ, "GIT_AUTHOR_NAME": "scout[bot]", "GIT_AUTHOR_EMAIL": AGENT,
                                               "GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com"})
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=other, check=True)
    subprocess.run(["git", "fetch", "-q", "origin", "+HEAD:refs/nstack-remote/base"], cwd=pushing, check=True)
    subprocess.run(["git", "switch", "-q", "-c", "d2-claim", "refs/nstack-remote/base"], cwd=pushing, check=True)
    monkeypatch.setenv("PRE_COMMIT_LOCAL_BRANCH", "d2-claim")
    _commit(pushing, "Start D2\n\nAgent-Session: s-2", AGENT)
    assert hygiene.run(pushing) == 0, capsys.readouterr().out


def test_the_refs_pre_commit_names_are_the_ones_read(pushing, capsys, monkeypatch):
    """D308: pre-commit names the ref pushed (TO_REF) and what the remote had (FROM_REF, zeros for a new
    branch): only the commits between are the push's."""
    _commit(pushing, "Unnamed, already pushed under another name", AGENT)
    before = subprocess.run(["git", "rev-parse", "HEAD"], cwd=pushing, capture_output=True, text=True).stdout.strip()
    _commit(pushing, "Named\n\nAgent-Session: s-3", AGENT)
    after = subprocess.run(["git", "rev-parse", "HEAD"], cwd=pushing, capture_output=True, text=True).stdout.strip()
    monkeypatch.setenv("PRE_COMMIT_TO_REF", after)
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", before)
    assert hygiene.run(pushing) == 0, capsys.readouterr().out
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "0" * 40)
    assert hygiene.run(pushing) == 1
    output = capsys.readouterr().out
    assert "Unnamed, already pushed" in output and "A tracked file is read" not in output, output


def test_what_refs_nstack_remote_holds_is_the_remote_s(pushing, capsys, monkeypatch):
    """D308: an agent's own commit the forge holds, fetched by nstack claim past a stale origin/main."""
    remote = pushing.parent / "remote.git"
    other = pushing.parent / "older"
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
    _commit(other, "An agent's commit of before the rule", AGENT)
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=other, check=True)
    subprocess.run(["git", "fetch", "-q", "origin", "+HEAD:refs/nstack-remote/base"], cwd=pushing, check=True)
    subprocess.run(["git", "switch", "-q", "-c", "d3-claim", "refs/nstack-remote/base"], cwd=pushing, check=True)
    monkeypatch.setenv("PRE_COMMIT_LOCAL_BRANCH", "d3-claim")
    assert hygiene.run(pushing) == 0, capsys.readouterr().out


def test_a_commit_the_forge_made_of_the_agent_s_work_is_not_the_agent_s(pushing, capsys):
    (pushing / "notes.md").write_text("forge\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=pushing, check=True)
    subprocess.run(["git", "commit", "-q", "--no-verify", "-m", "Squash, its session not read"], cwd=pushing, check=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "scout[bot]", "GIT_AUTHOR_EMAIL": AGENT,
                        "GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com"})
    assert hygiene.run(pushing) == 0, capsys.readouterr().out
