from django.db import IntegrityError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsMBRAuthor
from shared.site_scoping import require_site
from rest_framework.response import Response

from . import mbr_generator, regulatory_triggers
from .stage_library import LIBRARY, LIBRARY_STATUS, available_forms


def _body_or_400(request):
    """Request body must be a JSON object; anything else is a client error, not a 500."""
    if not isinstance(request.data, dict):
        return None, Response({'error': 'Request body must be a JSON object.'}, status=400)
    return request.data, None


def _formula(d):
    f = d.get('yield_formula', '')
    return f if isinstance(f, str) else ''


def _build(d):
    """Build a skeleton from request data; returns (skeleton, error_response)."""
    try:
        return mbr_generator.build_skeleton(
            d['product'], d['dosage_form'], d.get('batch_size', ''),
            d.get('parameters'), d.get('excluded_stage_keys')), None
    except (mbr_generator.UnknownDosageForm, mbr_generator.InvalidInput) as e:
        return None, Response({'error': str(e)}, status=400)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def stage_library(request):
    """List dosage forms; ?form=<key> returns the full stage list."""
    form = request.query_params.get('form')
    if form:
        if form not in LIBRARY:
            return Response({'error': f'Unknown dosage form "{form}".'}, status=404)
        return Response({'library_status': LIBRARY_STATUS, 'form': form, **LIBRARY[form]})
    return Response({'library_status': LIBRARY_STATUS, 'forms': available_forms()})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def mbr_skeleton(request):
    """Build (not save) an MBR skeleton and validate it. Body: product, dosage_form, batch_size,
    parameters, excluded_stage_keys, theoretical_yield, yield_formula."""
    d, err = _body_or_400(request)
    if err:
        return err
    if not d.get('product') or not d.get('dosage_form'):
        return Response({'error': 'product and dosage_form are required.'}, status=400)
    sk, err = _build(d)
    if err:
        return err
    check = mbr_generator.validate_skeleton(sk, d.get('theoretical_yield'), _formula(d))
    return Response({'skeleton': sk, 'validation': check})


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsMBRAuthor])
def mbr_create(request):
    """Persist a draft MBR from a skeleton request. Blocks if validation has blocking items."""
    d, err = _body_or_400(request)
    if err:
        return err
    if not d.get('product') or not d.get('dosage_form') or not d.get('version'):
        return Response({'error': 'product, dosage_form and version are required.'}, status=400)
    version = d['version']
    if not isinstance(version, str) or len(version) > 20:
        return Response({'error': 'version must be a string of at most 20 characters.'}, status=400)
    variant = d.get('variant', '')
    if not isinstance(variant, str) or len(variant) > 50:
        return Response({'error': 'variant must be a string of at most 50 characters.'}, status=400)
    sk, err = _build(d)
    if err:
        return err
    check = mbr_generator.validate_skeleton(sk, d.get('theoretical_yield'), _formula(d))
    if check['blocking']:
        return Response({'error': 'MBR has blocking validation items.', 'validation': check}, status=422)

    from batch_records.models import MasterBatchRecord
    # Golden rule 6: the server assigns the user's site; the check below only looks inside that site.
    site = require_site(request.user)
    exists_msg = {'error': 'An MBR with this product, version and variant already exists.'}
    if MasterBatchRecord.objects.filter(site=site, product=d['product'], version=version, variant=variant).exists():
        return Response(exists_msg, status=409)
    try:
        mbr = mbr_generator.persist_mbr(
            sk, version, request.user, d.get('theoretical_yield'), _formula(d), site=site, variant=variant)
    except IntegrityError:
        # Lost a race with a concurrent create of the same product+version at this site.
        return Response(exists_msg, status=409)
    return Response({'id': str(mbr.pk), 'status': mbr.status, 'steps': mbr.steps.count(),
                     'validation': check}, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def regulatory_triggers_view(request):
    """Triage a change against the draft regulatory-trigger ruleset."""
    d, err = _body_or_400(request)
    if err:
        return err
    problems = regulatory_triggers.validate_facts(d)
    if problems:
        return Response({'error': 'Invalid change facts.', 'problems': problems}, status=400)
    return Response(regulatory_triggers.evaluate(d))
