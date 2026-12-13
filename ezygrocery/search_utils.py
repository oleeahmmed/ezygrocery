"""Product search that understands Bangla, Banglish and English.

Catalog names are mostly English, so common grocery words typed in Bangla
(চাল) or Banglish (chal) are expanded to their English names (rice) as well.
Each word of the query must match (AND); any spelling of a word may match (OR).
"""
from django.db.models import Case, IntegerField, Q, Value, When

# English name: Bangla spellings + Banglish spellings customers actually type.
_WORDS = {
    'rice': 'চাল চাউল ভাত chal chaal chal chaul',
    'lentil': 'ডাল dal daal',
    'dal': 'ডাল dal daal',
    'oil': 'তেল tel tael',
    'soybean': 'সয়াবিন সয়াবিন soyabin soybin soyabean',
    'mustard': 'সরিষা সরিসা shorisha sorisha sarisha',
    'egg': 'ডিম dim deem',
    'onion': 'পেঁয়াজ পেয়াজ পিয়াজ পিঁয়াজ peyaj piyaj peyaz piaz',
    'potato': 'আলু alu aloo',
    'garlic': 'রসুন roshun rosun',
    'ginger': 'আদা ada',
    'chili': 'মরিচ মরিচের morich marich',
    'chilli': 'মরিচ morich',
    'turmeric': 'হলুদ holud',
    'cumin': 'জিরা jira zira',
    'coriander': 'ধনিয়া ধনে dhonia dhoniya',
    'salt': 'লবণ লবন নুন lobon lobon nun',
    'sugar': 'চিনি chini',
    'flour': 'আটা ময়দা ময়দা ata atta moyda maida',
    'atta': 'আটা ata',
    'milk': 'দুধ dudh dudh',
    'tea': 'চা cha',
    'coffee': 'কফি kofi',
    'biscuit': 'বিস্কুট বিস্কিট biskut biscut',
    'noodles': 'নুডুলস নুডলস nudols nudls',
    'bread': 'রুটি পাউরুটি ruti pauruti',
    'butter': 'মাখন makhon',
    'ghee': 'ঘি ghi',
    'honey': 'মধু modhu',
    'fish': 'মাছ মাছের mach maach mas',
    'meat': 'মাংস মাংশ mangsho mangso',
    'chicken': 'মুরগি মুরগী murgi murgi',
    'beef': 'গরু গরুর goru gorur',
    'mutton': 'খাসি খাসির khashi khasi',
    'banana': 'কলা kola',
    'apple': 'আপেল apel',
    'orange': 'কমলা komola',
    'mango': 'আম aam',
    'tomato': 'টমেটো টমাটো tometo',
    'cucumber': 'শসা shosha sosha',
    'lemon': 'লেবু lebu',
    'brinjal': 'বেগুন begun',
    'pumpkin': 'কুমড়া কুমড়া kumra',
    'spinach': 'শাক shak',
    'water': 'পানি pani',
    'juice': 'জুস jus',
    'soap': 'সাবান saban',
    'shampoo': 'শ্যাম্পু শ্যাম্পো shampu',
    'toothpaste': 'টুথপেস্ট মাজন tutpest majon',
    'detergent': 'ডিটারজেন্ট গুঁড়া সাবান detarjent',
    'diaper': 'ডায়াপার ডায়াপার dayaper',
    'chocolate': 'চকলেট চকোলেট chokolet',
    'chips': 'চিপস chips',
    'semai': 'সেমাই shemai',
    'vermicelli': 'সেমাই semai shemai',
    'chira': 'চিড়া চিড়া chira',
    'muri': 'মুড়ি মুড়ি muri',
    'yogurt': 'দই doi',
    'sweet': 'মিষ্টি misti mishti',
}

_ALIASES = {}
_SPELLINGS = {}
for _en, _others in _WORDS.items():
    for _w in [_en] + _others.split():
        _ALIASES.setdefault(_w.lower(), set()).add(_en)
        # Names like "Deshi Peyaj" use Banglish; skip short ones (dim, chal) that hit unrelated words (Chaldal).
        if len(_w) >= 5 or _w == _en:
            _SPELLINGS.setdefault(_en, set()).add(_w.lower())


def word_forms(word):
    """Every spelling to look for when the customer typed `word`."""
    w = word.lower()
    ens = set(_ALIASES.get(w, set()))
    # Bangla typed partially ("পেঁয়া") or Banglish prefix ("chaa") still hits the dictionary.
    if not ens and len(w) >= 2:
        ens = {en for alias, found in _ALIASES.items() if alias.startswith(w) for en in found}
    forms = {w}
    for en in ens:
        forms |= _SPELLINGS[en]
    return forms


def _has(field, form):
    """`field` contains `form`; Latin words must start a word, so "oil" doesn't hit "Toilet"."""
    if not form.isascii():
        return Q(**{f'{field}__icontains': form})
    return (Q(**{f'{field}__istartswith': form}) | Q(**{f'{field}__icontains': f' {form}'})
            | Q(**{f'{field}__icontains': f'({form}'}) | Q(**{f'{field}__icontains': f'-{form}'}))


def product_search_q(query, prefix='master_product__'):
    """Q for products whose name / Bangla name / brand / category match every word of `query`."""
    q = Q()
    for word in (query or '').split()[:6]:
        any_form = Q()
        for form in word_forms(word):
            any_form |= (_has(f'{prefix}name', form) | _has(f'{prefix}name_bn', form)
                         | _has(f'{prefix}brand', form) | _has(f'{prefix}category__name', form))
        q &= any_form
    return q


def product_rank(query, prefix='master_product__'):
    """Score for ordering matches: name hit 2, name starts with it +1, category hit 1 (per spelling)."""
    parts = []
    for word in (query or '').split()[:6]:
        for form in word_forms(word):
            name = _has(f'{prefix}name', form) | _has(f'{prefix}name_bn', form)
            start = Q(**{f'{prefix}name__istartswith': form}) | Q(**{f'{prefix}name_bn__istartswith': form})
            parts += [
                Case(When(name, then=Value(2)), default=Value(0), output_field=IntegerField()),
                Case(When(start, then=Value(1)), default=Value(0), output_field=IntegerField()),
                Case(When(_has(f'{prefix}category__name', form), then=Value(1)),
                     default=Value(0), output_field=IntegerField()),
            ]
    total = Value(0, output_field=IntegerField())
    for part in parts:
        total = total + part
    return total
