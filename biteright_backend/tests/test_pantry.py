"""Unit tests for pantry.py (re-checking saved pantry items when the profile changes).

Run with:
    cd biteright_backend
    python -m pytest tests/test_pantry.py -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pantry


def _fake_analyze(calls):
    """Stand-in for the real analysis: unsafe when the text names one of the user's allergies."""
    def analyze(ingredients_text, allergies, diets):
        calls.append((ingredients_text, list(allergies), list(diets)))
        hit = [a for a in allergies if a in ingredients_text.lower()]
        return {
            'risk_level': 'unsafe' if hit else 'safe',
            'risk_score': 90 if hit else 5,
            'allergens_detected': hit,
            'alerts': [],
        }
    return analyze


def _saved_item(fingerprint=None, text='Wheat flour, sugar, peanuts'):
    item = {
        'product_name': 'Crunchy Bar',
        'ingredients_text': text,
        'verdict': 'safe',
        'risk_level': 'safe',
        'safety_category': 'safe',
    }
    if fingerprint is not None:
        item['profile_fingerprint'] = fingerprint
    return item


class TestProfileLists:
    def test_reads_allergies_and_dietary_restrictions(self):
        assert pantry.profile_lists({'allergies': ['peanut'], 'dietary_restrictions': ['halal']}) == (['peanut'], ['halal'])

    def test_falls_back_to_legacy_diets_field(self):
        assert pantry.profile_lists({'allergies': [], 'diets': ['vegan']}) == ([], ['vegan'])

    def test_missing_profile_is_empty(self):
        assert pantry.profile_lists(None) == ([], [])
        assert pantry.profile_lists({'allergies': None}) == ([], [])


class TestProfileFingerprint:
    def test_order_does_not_matter(self):
        assert (pantry.profile_fingerprint(['peanut', 'milk'], ['halal'])
                == pantry.profile_fingerprint(['milk', 'peanut'], ['halal']))

    def test_adding_an_allergy_changes_it(self):
        assert (pantry.profile_fingerprint(['milk'], [])
                != pantry.profile_fingerprint(['milk', 'peanut'], []))

    def test_allergy_and_diet_lists_are_kept_apart(self):
        assert pantry.profile_fingerprint(['vegan'], []) != pantry.profile_fingerprint([], ['vegan'])

    def test_severity_changes_it(self):
        low = [{'id': 'peanut', 'severity': 'low'}]
        high = [{'id': 'peanut', 'severity': 'high'}]
        assert pantry.profile_fingerprint(low, []) != pantry.profile_fingerprint(high, [])


class TestRefreshedFields:
    def test_item_saved_before_new_allergy_is_rechecked(self):
        """The bug: an item saved as safe must turn unsafe once the user adds that allergy."""
        calls = []
        old = pantry.profile_fingerprint(['milk'], [])
        new = pantry.profile_fingerprint(['milk', 'peanut'], [])

        updates = pantry.refreshed_fields(_saved_item(old), new, ['milk', 'peanut'], [], _fake_analyze(calls))

        assert updates['verdict'] == 'unsafe'
        assert updates['risk_level'] == 'unsafe'
        assert updates['allergens_detected'] == ['peanut']
        assert updates['analysis']['risk_level'] == 'unsafe'
        assert updates['profile_fingerprint'] == new
        assert calls == [('Wheat flour, sugar, peanuts', ['milk', 'peanut'], [])]

    def test_item_checked_against_current_profile_is_left_alone(self):
        calls = []
        current = pantry.profile_fingerprint(['milk'], [])

        assert pantry.refreshed_fields(_saved_item(current), current, ['milk'], [], _fake_analyze(calls)) is None
        assert calls == []

    def test_item_saved_before_fingerprints_existed_is_rechecked(self):
        calls = []
        current = pantry.profile_fingerprint(['peanut'], [])

        updates = pantry.refreshed_fields(_saved_item(), current, ['peanut'], [], _fake_analyze(calls))

        assert updates['verdict'] == 'unsafe'
        assert updates['profile_fingerprint'] == current

    def test_item_without_ingredient_text_is_left_alone(self):
        calls = []
        current = pantry.profile_fingerprint(['peanut'], [])

        assert pantry.refreshed_fields(_saved_item(text='  '), current, ['peanut'], [], _fake_analyze(calls)) is None
        assert calls == []
