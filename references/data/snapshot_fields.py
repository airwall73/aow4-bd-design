"""2026-12-10 bilingual export discrepancies. Leave both downloaded files intact."""
import json
from pathlib import Path


def _fields():
    version = Path(__file__).resolve().parents[1] / 'version.json'
    if json.loads(version.read_bytes()).get('official_updated_iso') != '2026-12-10':
        return {}, {}
    # Only these slugs changed on EN while ZH still matches the 19 November export.
    abilities = {
        'chilling_ray_ability_000004E000000133': ('damage',),
        'magic_blast_(single)_ability_000004E000000130': ('range',),
        'melee_strike_(base)_ability_000004D000000831': ('modifiers',),
        'hs_champion_command_ability_hs_champion_command': ('notes',),
        'hs_champion_decisive_command_ability_hs_champion_decisive_command': ('notes',),
        'hs_champion_coordinated_command_ability_hs_champion_coordinated_command': ('notes',),
    }
    units = {5360119185715: ('hp', 'resistance'), 5360119185712: ('hp', 'armor', 'resistance')}
    return abilities, units


ABILITIES, UNITS = _fields()


def raw_row(kind, en, zh):
    """Choose a single unmodified record for query.py's raw-data mode."""
    if ((kind == 'abilities' and en.get('slug') in ABILITIES)
            or (kind == 'units' and en.get('resid') in UNITS)):
        return en
    return zh or en


def card(en, zh):
    """Keep local labels and use just the affected fields for derived cards."""
    keys = ABILITIES.get(en.get('slug')) or UNITS.get(en.get('resid'))
    if not keys:
        return zh or en
    return {**(zh or en), **{k: en[k] for k in keys}}

