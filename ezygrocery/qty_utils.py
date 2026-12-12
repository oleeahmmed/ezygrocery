import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

from ezygrocery.models import MasterProduct

QTY_MIN = Decimal('0.001')
QTY_STEP_WEIGHT = Decimal('0.25')
QTY_STEP_PACK = Decimal('1')
QTY_DECIMALS = 3

SALE_MODE_PACK = MasterProduct.SALE_MODE_PACK
SALE_MODE_WEIGHT = MasterProduct.SALE_MODE_WEIGHT


def to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError('Invalid quantity')


def get_qty_rules(sale_mode, min_order_qty=None, qty_step=None):
    """Return min qty, step, and unit label for a product."""
    mode = sale_mode or SALE_MODE_PACK
    if mode == SALE_MODE_WEIGHT:
        min_qty = to_decimal(min_order_qty) if min_order_qty is not None else QTY_STEP_WEIGHT
        step = to_decimal(qty_step) if qty_step is not None else QTY_STEP_WEIGHT
        unit = 'kg'
    else:
        min_qty = to_decimal(min_order_qty) if min_order_qty is not None else QTY_STEP_PACK
        step = to_decimal(qty_step) if qty_step is not None else QTY_STEP_PACK
        unit = 'pc'
    return min_qty, step, unit


def _round_to_step(qty, step):
    if step <= 0:
        return qty
    steps = (qty / step).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    return (steps * step).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)


def normalize_quantity(value, sale_mode=SALE_MODE_PACK, min_order_qty=None, qty_step=None):
    min_qty, step, _ = get_qty_rules(sale_mode, min_order_qty, qty_step)
    qty = _round_to_step(to_decimal(value), step)
    qty = qty.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
    if qty < min_qty:
        unit = 'kg' if sale_mode == SALE_MODE_WEIGHT else 'piece'
        raise ValueError(f'Minimum order is {min_qty} {unit}')
    if qty < QTY_MIN:
        raise ValueError(f'Minimum quantity is {QTY_MIN}')
    return qty


def quantity_exceeds_stock(quantity, stock):
    return to_decimal(quantity) > to_decimal(stock)


def format_weight_kg(qty_kg):
    """Human-readable weight: 0.25 -> 250g, 1.5 -> 1.5 kg."""
    qty = to_decimal(qty_kg)
    if qty < Decimal('1'):
        grams = (qty * Decimal('1000')).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        return f'{int(grams)}g'
    normalized = qty.normalize()
    text = format(normalized, 'f').rstrip('0').rstrip('.')
    return f'{text} kg'


def format_quantity_display(quantity, sale_mode=SALE_MODE_PACK, weight_label=''):
    qty = to_decimal(quantity)
    if sale_mode == SALE_MODE_WEIGHT:
        return format_weight_kg(qty)
    qty_text = format(qty.normalize(), 'f').rstrip('0').rstrip('.')
    suffix = f' ({weight_label})' if weight_label else ''
    return f'{qty_text} pc{suffix}'


def price_label_for(sale_mode=SALE_MODE_PACK):
    return 'per kg' if sale_mode == SALE_MODE_WEIGHT else 'per pack'


def line_weight_kg(quantity, sale_mode=SALE_MODE_PACK, weight_kg=None):
    qty = to_decimal(quantity)
    if sale_mode == SALE_MODE_WEIGHT:
        return qty
    pack_weight = to_decimal(weight_kg) if weight_kg is not None else Decimal('0')
    return (pack_weight * qty).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)


def parse_weight_string_to_kg(weight_text):
    """Parse display weight like 500g, 1kg, 1.5 kg into kg."""
    if not weight_text:
        return None
    text = str(weight_text).strip().lower().replace(' ', '')
    match = re.match(r'^([\d.]+)\s*(kg|g|gm|gram|grams|ml|l)?$', text)
    if not match:
        return None
    amount = Decimal(match.group(1))
    unit = match.group(2) or 'kg'
    if unit in ('g', 'gm', 'gram', 'grams'):
        return (amount / Decimal('1000')).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
    if unit in ('ml', 'l'):
        # Treat liquid volume roughly as kg equivalent for delivery estimates.
        if unit == 'ml':
            return (amount / Decimal('1000')).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
        return amount.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
    return amount.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)


def product_qty_context(master_product):
    """Bundle sale metadata from a MasterProduct instance."""
    sale_mode = getattr(master_product, 'sale_mode', SALE_MODE_PACK) or SALE_MODE_PACK
    min_qty, step, unit = get_qty_rules(
        sale_mode,
        getattr(master_product, 'min_order_qty', None),
        getattr(master_product, 'qty_step', None),
    )
    return {
        'sale_mode': sale_mode,
        'min_order_qty': min_qty,
        'qty_step': step,
        'unit': unit,
        'weight_label': getattr(master_product, 'weight', '') or '',
        'weight_kg': getattr(master_product, 'weight_kg', None),
        'price_label': price_label_for(sale_mode),
    }
