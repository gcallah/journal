"""
Logins for people on the journal's records: temporary passwords made by
an editor, and people changing their own.

The journal isn't a high-security site, so temporary passwords aim to be
easy to read out and type while not being guessable: three common words
and two digits, e.g. "maple-river-stone-47" (about a billion
possibilities). Someone given one is asked to choose their own the next
time they log in. Passwords people choose must be at least MIN_LENGTH
characters.

Editors, Managing Editors and Deputy Editors (those who may see every
manuscript) may make temporary passwords. Accounts themselves are
BackEndCore users, keyed by email.
"""
import secrets

from backendcore.common.hashing import hash_str_and_salt
from backendcore.security.password import correct_pw
import backendcore.security.utils as sutils
import backendcore.users.query as usr

import manuscripts.core.access as acc
import people.query as pqry
from people.fields import NAME

MIN_LENGTH = 8
MUST_CHANGE = 'must_change_password'

WORDS = """
    acorn amber anchor apple arrow aspen autumn badge bamboo banjo
    barley basil basket beacon berry birch biscuit bison bloom blossom
    bonfire branch breeze brick bridge brook bubble bucket butter cabin
    cactus camel candle canoe canyon carrot castle cedar cello cherry
    chess cider cinder circle clay cliff clover coast cobalt cocoa comet
    copper coral cotton cougar crane crater cricket crystal daisy dawn
    delta desert dolphin dove dragon drum dune eagle elm ember fable
    falcon feather fern fiddle field flint flute forest fossil fountain
    fox garden garnet ginger glacier globe gold granite grape gravel
    grove hammer harbor harvest hazel heron hollow honey horizon island
    ivory jade jasmine jungle juniper kettle kite ladder lagoon lantern
    lark lemon lily lime linen lotus lynx magnet mango maple marble
    meadow melon mesa mint mirror moon moss mountain nectar nest nutmeg
    oak oasis ocean olive onyx opal orbit orchard otter owl paddle panda
    paper parrot peach pear pearl pebble pepper piano pillow pine planet
    plum pocket pond poppy prairie puzzle quail quartz quill rabbit
    radish rain raven reef ribbon ridge river robin rocket rose ruby
    saddle saffron sage salmon sand sapphire seed shell silver sky spark
    sparrow spring sprout spruce squirrel star stone storm stream summit
    sun sunset swan tablet tea thistle thunder tide tiger timber tomato
    topaz torch trail tulip tunnel turtle valley velvet vine violet
    walnut wave wheat willow window winter wolf wren yak yarrow zebra
    zinc
""".split()


def new_password() -> str:
    """Three random words and two digits, joined by hyphens."""
    words = [secrets.choice(WORDS) for _ in range(3)]
    return '-'.join(words + [f'{secrets.randbelow(100):02d}'])


def may_issue(email: str) -> bool:
    """May the person with this email make temporary passwords?"""
    return acc.may_see_all(email)


def _key(email) -> str:
    return (email or '').strip().lower()


def has_login(email: str) -> bool:
    return bool(email) and bool(usr.exists(_key(email)))


def _person(email):
    pqry.refresh()      # another web worker may have changed the record
    return pqry.fetch_by_email(_key(email))


def _set_flag(person: dict, value: bool):
    if bool(person.get(MUST_CHANGE)) != value:
        person[MUST_CHANGE] = value
        pqry.update(pqry.get_id(person), person)


def must_change(email: str) -> bool:
    """Is this person still on a temporary password?"""
    person = _person(email)
    return bool(person and person.get(MUST_CHANGE))


def _set_password(email: str, password: str):
    salt = sutils.gen_salt()
    usr.update_pw(email, salt, hash_str_and_salt(password, salt))


def issue(email: str) -> str:
    """
    Give the person on the records with this email a new temporary
    password, making them a login if they have none, and return it.
    ValueError if no one on the records has that email.
    """
    email = _key(email)
    person = _person(email)
    if not person:
        raise ValueError(f'No one on the records has the email {email}.')
    password = new_password()
    if usr.exists(email):
        _set_password(email, password)
    else:
        first, _, last = (person.get(NAME) or email).partition(' ')
        usr.create_user(email, first, last, password, sutils.gen_salt())
    _set_flag(person, True)
    return password


def change_password(email: str, current: str, new: str, again: str):
    """
    Change someone's password, given their current one. ValueError, with
    a message fit to show them, if it won't do.
    """
    email = _key(email)
    if not correct_pw(email, current or ''):
        raise ValueError('Your current password is not right.')
    if len(new or '') < MIN_LENGTH:
        raise ValueError(f'Please use at least {MIN_LENGTH} characters.')
    if new != again:
        raise ValueError("The new passwords don't match.")
    if new == current:
        raise ValueError('Please choose a password different from the '
                         'current one.')
    _set_password(email, new)
    person = _person(email)
    if person:
        _set_flag(person, False)
