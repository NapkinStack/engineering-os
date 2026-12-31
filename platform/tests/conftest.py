"""No test asks the real registry, the real forge or the person's gh login: `nstack doctor` reads the first for a newer
version (D91), the second for where an unpublished pin stands. No test waits on the machine's
end-to-end lock either: a real run of another project holds it for minutes, and a test that took it
hung the suite (D217) — each test has a runtime folder of its own. Nor does a test see the day
change under it (D235): the engine's clock is held at the day the run started. Nor does a test run
as the agent session the suite is started in (#741)."""

import datetime
import os
import types

import pytest

# The tests compute their dates once, when their module loads (TODAY, and the parameters built
# from it); the engine reads the clock at each call. A run crossing midnight had them a day apart:
# seven tests of test_plan.py failed for a date, never for a rule.
RUN_DAY = datetime.date.today()
BROWSER = os.environ.get("PAGE_BROWSER")


class _RunDay(datetime.date):
    @classmethod
    def today(cls) -> datetime.date:
        return RUN_DAY


HELD = types.SimpleNamespace(**{**{name: getattr(datetime, name) for name in dir(datetime)
                                   if not name.startswith("__")}, "date": _RunDay})


@pytest.fixture(autouse=True)
def _no_registry(monkeypatch):
    monkeypatch.setenv("NSTACK_REGISTRY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("GITHUB_API_URL", "http://127.0.0.1:9")
    # This repository's own pull request, as its CI names it, is no test's (#508): a test sets its own.
    monkeypatch.delenv("GITHUB_REF", raising=False)
    monkeypatch.delenv("GITHUB_HEAD_REF", raising=False)
    from napkinstack import settings  # nor the person's own gh login (D244)
    monkeypatch.setattr(settings, "_gh_token", lambda: None)


@pytest.fixture(autouse=True)
def _own_runtime(monkeypatch, tmp_path_factory):
    runtime = tmp_path_factory.mktemp("runtime")
    runtime.chmod(0o700)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))


@pytest.fixture(autouse=True)
def _run_day(monkeypatch):
    from napkinstack import pull_request
    from napkinstack.fitness import manifests, plan
    for module in (plan, manifests, pull_request):
        monkeypatch.setattr(module, "datetime", HELD)


def pytest_configure(config):
    """Once, before any fixture — a module's or a session's set up before a test's own (#741)."""
    from napkinstack import agent
    outside = agent.outside_session(os.environ)
    os.environ.clear()
    os.environ.update(outside)


@pytest.fixture(autouse=True)
def _outside_agent_session(monkeypatch):
    """Inside `nstack agent run`, the session's NSTACK_AGENT made update and config refuse an
    unsigned commit, and its gh folder and shim reached the settings tests (#741). Again before each
    test: some write os.environ directly. A test that wants a session sets one."""
    from napkinstack import agent
    outside = agent.outside_session(os.environ)
    for key in set(os.environ) - set(outside):
        monkeypatch.delenv(key)
    if "PATH" in outside:
        monkeypatch.setenv("PATH", outside["PATH"])


@pytest.fixture(scope="session")
def browser():
    """The real browser of the page's tests, `status_page/test_browser*.py`, skipped unless PAGE_BROWSER names one:

        uv run --group browser playwright install --only-shell chromium
        PAGE_BROWSER=chromium uv run --group browser pytest platform/tests/status_page -k browser

    or `firefox`, without `--only-shell`. Once named, a browser that does not start fails them: the job that
    runs them (.github/workflows/status-page.yml) is never green for having run none (D456)."""
    if not BROWSER:
        pytest.skip("PAGE_BROWSER names no browser")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        yield getattr(playwright, BROWSER).launch()


@pytest.fixture
def opened(browser, address):
    """Opens the page in a context of its own; no test may leave a script error."""
    contexts, errors = [], []

    def said(message):
        # Playwright's own Firefox script warns about itself on a slow start.
        if "chrome://juggler" not in message.text:
            errors.append(message.text)

    def opened(anchor="", page=address, init="", **options):
        context = browser.new_context(**{"color_scheme": "light", **options})
        context.set_default_timeout(5000)  # a broken page fails in seconds, not in 30 each
        contexts.append(context)
        if init:
            context.add_init_script(init)
        tab = context.new_page()
        tab.on("pageerror", lambda error: errors.append(str(error)))
        tab.on("console", said)
        tab.goto(page + anchor)
        return tab

    yield opened
    for context in contexts:
        context.close()
    assert not errors


@pytest.fixture
def served(browser):
    """Opens the page of `--live`, whose command is the test and whose clock is moved by hand."""
    import page_serving

    contexts, errors = [], []

    def served(anchor="", page=None, **options):
        context = browser.new_context(**{"color_scheme": "light", **options})
        context.set_default_timeout(5000)
        contexts.append(context)
        tab = context.new_page()
        tab.on("pageerror", lambda error: errors.append(str(error)))
        tab.clock.install(time=page_serving.READ)
        one = page_serving.Served(tab, page or page_serving.page())
        tab.route("**/*", one.answer)
        tab.goto(page_serving.ADDRESS + anchor)
        return one

    yield served
    for context in contexts:
        context.close()
    assert not errors
