"""Keep saved pantry verdicts in step with the user's current profile.

A pantry item stores the verdict from the moment its barcode was scanned. If the
user later adds an allergy, raises a severity or adds a diet, that verdict can be
wrong: an item saved as "safe" may now be unsafe for them.

Each pantry item records a fingerprint of the profile it was checked against.
When the pantry is read, items whose fingerprint no longer matches the current
profile (or that predate fingerprints) are analysed again from their stored
ingredient text.
"""

import hashlib
import json


def profile_lists(user_data):
    """Return (allergies, diets) from a user document, read the same way as the barcode lookup."""
    user_data = user_data or {}
    allergies = user_data.get('allergies') or []
    diets = user_data.get('dietary_restrictions', user_data.get('diets')) or []
    return list(allergies), list(diets)


def profile_fingerprint(allergies, diets):
    """Short, order-independent hash of the profile fields that decide a verdict."""
    def canonical(items):
        return sorted(json.dumps(item, sort_keys=True, default=str) for item in items or [])

    payload = json.dumps({'allergies': canonical(allergies), 'diets': canonical(diets)})
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]


def refreshed_fields(item, fingerprint, allergies, diets, analyze):
    """Fields to update on a pantry item checked against an older profile, or None.

    analyze(ingredients_text, allergies, diets) must return the analysis dict the
    barcode lookup stores (risk_level, risk_score, alerts, allergens_detected, ...).
    Items already checked against this profile, or with no ingredient text to
    re-check, return None.
    """
    if item.get('profile_fingerprint') == fingerprint:
        return None
    ingredients_text = (item.get('ingredients_text') or '').strip()
    if not ingredients_text:
        return None

    analysis = analyze(ingredients_text, allergies, diets)
    return {
        **analysis,
        'analysis': analysis,
        'verdict': analysis.get('risk_level', 'safe'),
        'profile_fingerprint': fingerprint,
    }
