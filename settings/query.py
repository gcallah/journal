"""
Journal-wide settings that editors may change.

Each setting is one record: its code, its value, who last changed it and
when. A setting nobody has changed has its default value.

Settings are read fresh from the database on every lookup rather than
from the in-process cache: the table is tiny, and a site served by
several worker processes must see an editor's change in all of them at
once.

The first settings are the aging limits. A manuscript ages by staying in
one state: it is GREEN for its first AGING_GREEN_DAYS there, YELLOW until
AGING_YELLOW_DAYS, and RED after that.
"""
import backendcore.common.time_fmts as tfmt
from backendcore.data.caching import needs_cache, get_cache

from journal_common.common import get_collect_name
import manuscripts.core.access as acc

DB = 'journalDB'
COLLECT = 'settings'
CACHE_NM = COLLECT

# Record fields.
CODE = 'code'
VALUE = 'value'
EDITOR = 'editor'
LAST_EDIT = 'last_edit'

# Settings.
AGING_GREEN_DAYS = 'aging_green_days'
AGING_YELLOW_DAYS = 'aging_yellow_days'

DEFAULTS = {
    AGING_GREEN_DAYS: 30,
    AGING_YELLOW_DAYS: 60,
}

LABELS = {
    AGING_GREEN_DAYS: 'Green for the first (days)',
    AGING_YELLOW_DAYS: 'Yellow until (days)',
}

MAX_DAYS = 3650


def needs_settings_cache(fn):
    return needs_cache(fn, CACHE_NM, DB,
                       get_collect_name(COLLECT),
                       key_fld=CODE,
                       sort_fld=CODE)


def may_change(email: str) -> bool:
    """
    May the person with this email change the settings? The same people
    who may see every manuscript: Editors, Managing and Deputy Editors.
    """
    return acc.may_see_all(email)


@needs_settings_cache
def _stored() -> dict:
    cache = get_cache(CACHE_NM)
    cache.clear_cache()
    return cache.fetch_dict()


def get(code: str):
    """A setting's value: what an editor saved, else its default."""
    if code not in DEFAULTS:
        raise ValueError(f'No setting {code!r}')
    rec = _stored().get(code)
    if rec is None or rec.get(VALUE) in (None, ''):
        return DEFAULTS[code]
    return type(DEFAULTS[code])(rec[VALUE])


def get_all() -> dict:
    return {code: get(code) for code in DEFAULTS}


@needs_settings_cache
def _save(code: str, value, editor: str):
    cache = get_cache(CACHE_NM)
    rec = {VALUE: str(value), EDITOR: editor,
           LAST_EDIT: str(tfmt.today())}
    if code in _stored():
        cache.update(code, rec)
    else:
        cache.add({CODE: code, **rec})
    cache.clear_cache()


def _days(value, label) -> int:
    try:
        days = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f'{label} must be a whole number of days.')
    if not 1 <= days <= MAX_DAYS:
        raise ValueError(f'{label} must be between 1 and {MAX_DAYS} days.')
    return days


def set_aging(green_days, yellow_days, editor: str) -> dict:
    """
    Save the aging limits. Raises ValueError, with a message fit to show
    the editor, if they aren't whole numbers of days with green before
    yellow.
    """
    green = _days(green_days, 'The green limit')
    yellow = _days(yellow_days, 'The yellow limit')
    if yellow <= green:
        raise ValueError('The yellow limit must be later than the green one.')
    _save(AGING_GREEN_DAYS, green, editor)
    _save(AGING_YELLOW_DAYS, yellow, editor)
    return {AGING_GREEN_DAYS: green, AGING_YELLOW_DAYS: yellow}


def aging_limits() -> tuple:
    """(green days, yellow days)."""
    return get(AGING_GREEN_DAYS), get(AGING_YELLOW_DAYS)
