import re
from pathlib import Path
import pytest
from app.ai import explainer, interpreter
from app.ai.parser import parse_message, spoken
from app.rules.tn_residential import RULES, run_all
from tests.ai_eval.run import main


def test_what_it_cannot_do_becomes_a_question(make):
    assert interpreter.interpret("please sing me a song", make(), None, "en")[0].op == "ask_clarification"
    assert interpreter.interpret("ஒரு பாட்டுப் பாடு", make(), None, "ta")[0].op == "ask_clarification"


def test_nothing_outside_this_project_is_asked():
    """No keys, no language model, and no web calls anywhere in the server."""
    root = Path(explainer.__file__).parent.parent
    outside = r"^\s*(?:import|from)\s+(?:\w*ai|google|httpx|requests|aiohttp|urllib\.request|http\.client|socket)\b|api[_-]?key"
    for f in root.rglob("*.py"):
        assert not re.search(outside, f.read_text(encoding="utf-8"), re.I | re.M), f


def test_accuracy_target():
    assert main() >= 0.85


def test_both_languages_have_the_same_text():
    en, ta = explainer.text("en"), explainer.text("ta")
    for part in ("titles", "rules", "rooms", "ops", "say"):
        assert en[part].keys() == ta[part].keys()
    for rule in RULES:
        assert en["rules"][rule.id].keys() == ta["rules"][rule.id].keys()
        for status, line in en["rules"][rule.id].items():
            holes = set(re.findall(r"{(\w+)}", line))
            assert holes == set(re.findall(r"{(\w+)}", ta["rules"][rule.id][status])), (rule.id, status)


@pytest.mark.parametrize("lang", ["en", "ta"])
def test_every_check_can_be_explained(make, op, lang):
    from app.ops.engine import apply_all
    from test_ops import BASE
    for p in (make(), apply_all(make(), [op(n, **k) for n, k in BASE])):
        for c in run_all(p):
            assert explainer.explain(c, p, lang)


@pytest.mark.parametrize("heard, typed", [
    ("three BHK two bathrooms ground plus one car parking", "3bhk, 2 bathrooms, g+1, car parking"),
    ("two b h k with one bathroom", "2bhk with 1 bathroom"),
    ("1 bedroom 2 bathrooms hall kitchen", "1 bedroom, 2 bathrooms, hall, kitchen"),
    ("மூன்று பிஹெச்கே வீடு வேண்டும் இரண்டு குளியலறை", "3 பிஎச்கே வீடு வேண்டும், 2 குளியலறை"),
])
def test_speech_without_commas_or_digits_means_the_same(make, heard, typed):
    def rooms(text):
        got = [(o.op, o.params) for o in parse_message(text, make(), None, "en")]
        return sorted(got, key=str)
    assert rooms(heard) == rooms(typed)


@pytest.mark.parametrize("heard, written", [
    ("make the kitchen twelve by ten feet", "make the kitchen 12 by 10 feet"),
    ("make bedroom two twenty five feet by twelve feet", "make bedroom 2 25 feet by 12 feet"),
    ("add two bathrooms", "add two bathrooms"),
])
def test_spoken_numbers(heard, written):
    assert spoken(heard) == written
