"""
MBR skeleton generator and draft validator.

Layered and deterministic: template (stage_library) + product data (user-supplied).
AI wording is applied later and optionally; this module never fabricates limits.
"""
from decimal import Decimal, InvalidOperation

from .stage_library import LIBRARY, LIBRARY_STATUS

# MasterBatchRecord.theoretical_yield is DecimalField(max_digits=12, decimal_places=3)
MAX_YIELD = Decimal('1000000000')
YIELD_PLACES = Decimal('0.001')


class UnknownDosageForm(ValueError):
    pass


class InvalidInput(ValueError):
    """Request data has the wrong shape or type (maps to HTTP 400)."""


def parse_yield(value):
    """Return (Decimal, None) for a valid positive yield, else (None, reason). None/'' are 'not defined'."""
    if value in (None, ''):
        return None, 'not defined'
    if isinstance(value, bool):
        return None, 'must be a number'
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None, 'must be a number'
    if not d.is_finite():
        return None, 'must be a finite number'
    if d <= 0:
        return None, 'must be greater than zero'
    if d >= MAX_YIELD:
        return None, 'is too large'
    if d != d.quantize(YIELD_PLACES):
        return None, 'allows at most 3 decimal places'
    return d, None


LIMIT_FIELDS = ('lower_limit', 'upper_limit')
MAX_LIMIT = Decimal('10000000000')


def _limit(params, field):
    """A user-supplied numeric limit as Decimal, or None. Never invented: absent means no machine-checkable limit."""
    raw = params.get(field)
    if raw is None or raw == '':
        return None
    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
        raise InvalidInput(f'{field} must be a number.')
    try:
        d = Decimal(str(raw).strip())
    except InvalidOperation:
        raise InvalidInput(f'{field} must be a number.')
    if not d.is_finite() or abs(d) >= MAX_LIMIT or d != d.quantize(Decimal('0.0001')):
        raise InvalidInput(f'{field} must be a finite number with at most 4 decimal places.')
    return d


def _check_inputs(product, dosage_form, batch_size, parameters, excluded_stage_keys):
    """Validate types of user-supplied data; return normalised (batch_size, parameters, excluded list)."""
    if not isinstance(product, str) or not product.strip():
        raise InvalidInput('product must be a non-empty string.')
    if len(product) > 200:
        raise InvalidInput('product must be at most 200 characters.')
    if not isinstance(dosage_form, str):
        raise InvalidInput('dosage_form must be a string.')
    if batch_size is None:
        batch_size = ''
    if isinstance(batch_size, bool) or not isinstance(batch_size, (str, int, float)):
        raise InvalidInput('batch_size must be a string or number.')
    batch_size = str(batch_size)
    if parameters is None:
        parameters = {}
    if not isinstance(parameters, dict):
        raise InvalidInput('parameters must be an object keyed by stage key.')
    for key, val in parameters.items():
        if not isinstance(val, dict):
            raise InvalidInput(f'parameters["{key}"] must be an object.')
        for field in ('expected_range', 'notes'):
            if field in val and not isinstance(val[field], str):
                raise InvalidInput(f'parameters["{key}"].{field} must be a string.')
        low, high = _limit(val, 'lower_limit'), _limit(val, 'upper_limit')
        if low is not None and high is not None and low > high:
            raise InvalidInput(f'parameters["{key}"]: lower_limit cannot be above upper_limit.')
    if excluded_stage_keys is None:
        excluded_stage_keys = []
    if not isinstance(excluded_stage_keys, list) or not all(isinstance(k, str) for k in excluded_stage_keys):
        raise InvalidInput('excluded_stage_keys must be a list of stage keys.')
    return batch_size, parameters, excluded_stage_keys


def build_skeleton(product, dosage_form, batch_size='', parameters=None, excluded_stage_keys=None):
    """
    Return {product, dosage_form, library_status, steps:[...], warnings:[...]}.

    parameters: optional {stage_key: {'expected_range': '98.0-102.0', 'notes': '...'}} supplied by the user.
    Stages in excluded_stage_keys are omitted (e.g. coating) with a warning recording the exclusion.
    """
    batch_size, parameters, excluded_stage_keys = _check_inputs(
        product, dosage_form, batch_size, parameters, excluded_stage_keys)
    if dosage_form not in LIBRARY:
        raise UnknownDosageForm(f'Unknown dosage form "{dosage_form}". Available: {", ".join(LIBRARY)}')
    template = LIBRARY[dosage_form]
    known_keys = {st['key'] for st in template['stages']}
    # A typo here would silently drop a user-supplied limit or exclusion, so reject it.
    unknown = sorted((set(parameters) | set(excluded_stage_keys)) - known_keys)
    if unknown:
        raise InvalidInput(f'Unknown stage key(s) for {dosage_form}: {", ".join(unknown)}.')
    excluded = set(excluded_stage_keys)
    steps, warnings = [], []
    n = 0
    for stage in template['stages']:
        if stage['key'] in excluded:
            warnings.append(
                f'Stage "{stage["title"]}" excluded by author - document the justification in the MBR header.')
            continue
        n += 1
        p = parameters.get(stage['key'], {})
        steps.append({
            'step_number': n,
            'stage_key': stage['key'],
            'title': stage['title'],
            'instruction': stage['instruction'],
            'records': list(stage['records']),
            'is_critical': stage['critical'],
            'esig_required': stage['critical'],
            'ipqc_suggested': list(stage['ipqc']),
            'expected_range': p.get('expected_range', ''),
            'lower_limit': '' if _limit(p, 'lower_limit') is None else str(_limit(p, 'lower_limit')),
            'upper_limit': '' if _limit(p, 'upper_limit') is None else str(_limit(p, 'upper_limit')),
            'notes': p.get('notes', ''),
        })
    return {
        'product': product,
        'dosage_form': dosage_form,
        'dosage_form_label': template['label'],
        'batch_size': batch_size,
        'library_status': LIBRARY_STATUS,
        'steps': steps,
        'warnings': warnings,
    }


def validate_skeleton(skeleton, theoretical_yield=None, yield_formula=''):
    """
    Return {'blocking': [...], 'advisory': [...]}.
    An MBR must have zero blocking items before it can be sent for approval.
    """
    blocking, advisory = [], []
    steps = skeleton.get('steps', [])
    keys = {s.get('stage_key') for s in steps}
    form = skeleton.get('dosage_form')

    if not skeleton.get('product'):
        blocking.append('Product name is missing.')
    if not skeleton.get('batch_size'):
        blocking.append('Batch size is missing.')
    _, yield_problem = parse_yield(theoretical_yield)
    if yield_problem == 'not defined':
        blocking.append('Theoretical yield is not defined.')
    elif yield_problem:
        blocking.append(f'Theoretical yield {yield_problem}.')
    if not (yield_formula or '').strip():
        blocking.append('Yield calculation formula is not defined.')

    for must in ('line_clearance', 'yield_reconciliation', 'batch_review'):
        if must not in keys:
            blocking.append(f'Mandatory stage "{must}" is missing.')
    if form in LIBRARY:
        template_keys = {s['key'] for s in LIBRARY[form]['stages']}
        if 'dispensing' in template_keys and 'dispensing' not in keys:
            blocking.append('Mandatory stage "dispensing" is missing.')

    for s in steps:
        if s.get('is_critical') and not s.get('esig_required'):
            blocking.append(f'Step {s["step_number"]} ({s["title"]}) is critical but does not require e-signature.')
        if not s.get('records'):
            blocking.append(f'Step {s["step_number"]} ({s["title"]}) has no recorded fields.')
        if s.get('ipqc_suggested') and not (s.get('expected_range') or s.get('lower_limit') or s.get('upper_limit')):
            advisory.append(
                f'Step {s["step_number"]} ({s["title"]}): IPQC parameters suggested '
                f'({", ".join(s["ipqc_suggested"])}) but no limits defined - add from the approved specification.')

    return {'blocking': blocking, 'advisory': advisory}


def persist_mbr(skeleton, version, user, theoretical_yield=None, yield_formula='', site=None, variant=''):
    """Create a draft MasterBatchRecord + MBRSteps. created_by/site come from the server, never the client."""
    from django.db import transaction
    from batch_records.models import MasterBatchRecord, MBRStep

    with transaction.atomic():
        mbr = MasterBatchRecord.objects.create(
            product=skeleton['product'],
            version=version,
            variant=variant,
            status='draft',
            theoretical_yield=parse_yield(theoretical_yield)[0],
            yield_formula=yield_formula,
            description=(
                f'Generated by Document Studio from template "{skeleton["dosage_form"]}" '
                f'(library {LIBRARY_STATUS["version"]}, expert_reviewed={LIBRARY_STATUS["expert_reviewed"]}). '
                f'Batch size: {skeleton.get("batch_size", "")}.'),
            created_by=user,
            modified_by=user,
            site=site,
            source_template=skeleton['dosage_form'],
            source_template_version=LIBRARY_STATUS['version'],
        )
        for s in skeleton['steps']:
            text = f'{s["title"]}: {s["instruction"]} Record: {"; ".join(s["records"])}.'
            if s.get('ipqc_suggested'):
                text += f' IPQC: {", ".join(s["ipqc_suggested"])}.'
            MBRStep.objects.create(
                mbr=mbr,
                step_number=s['step_number'],
                description=text,
                is_critical=s['is_critical'],
                esig_required=s['esig_required'],
                expected_range=s.get('expected_range', ''),
                lower_limit=Decimal(s['lower_limit']) if s.get('lower_limit') else None,
                upper_limit=Decimal(s['upper_limit']) if s.get('upper_limit') else None,
            )
    return mbr
