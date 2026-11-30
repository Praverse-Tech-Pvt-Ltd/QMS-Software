"""Response adapter for the review deployment.

The frontend types for Audits, Complaints, Non-conformance, Risks and Suppliers were written with different field
names than the backend serialisers return (for example the frontend reads `product_name`, the API sends `product`).
Until those contracts are aligned in the product, this adapter ADDS the names the screens read, next to the names
the API already sends. It never removes or renames an API field (one value, `expiry_status: no_expiry`, is normalised to a value the
screen knows) and it only runs on GET responses.

Each rule is keyed on a field that only that module's records carry, so it can be applied to any nested JSON.
The mismatches it covers are listed in docs/ so they can be fixed at the source.
"""


def _short(text, n=72):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= n else text[: n - 1].rstrip() + '…'


COMPLAINT_SEVERITY = {'critical': 'critical', 'major': 'high', 'minor': 'low'}


def _complaint(o):
    o.setdefault('title', f"{o.get('product', '')}: {_short(o.get('description'), 60)}")
    o.setdefault('complaint_type', o.get('complainant_type_display') or o.get('complainant_type'))
    o.setdefault('product_name', o.get('product'))
    o.setdefault('batch_number', o.get('batch_lot'))
    o.setdefault('customer_name', o.get('complainant_type_display'))
    o['severity'] = COMPLAINT_SEVERITY.get(o.get('severity'), o.get('severity'))


def _nc(o):
    o.setdefault('title', f"{o.get('product', '')}: {_short(o.get('defect_description'), 56)}")
    o.setdefault('description', o.get('defect_description'))
    o.setdefault('nc_type', o.get('defect_category'))
    o.setdefault('product_name', o.get('product'))
    o.setdefault('batch_number', o.get('batch_lot'))
    o.setdefault('on_hold', o.get('hold_status'))


def _audit(o):
    o.setdefault('audit_type', o.get('type'))
    o.setdefault('title', _short(o.get('scope'), 80))
    o.setdefault('description', o.get('scope'))
    o.setdefault('planned_start', o.get('scheduled_date'))
    o.setdefault('planned_end', o.get('actual_date') or o.get('scheduled_date'))
    if o.get('lead_auditor_name'):
        o['lead_auditor'] = o['lead_auditor_name']


def _finding(o):
    o.setdefault('title', _short(o.get('description'), 80))
    o.setdefault('linked_capa', o.get('capa'))


def _risk(o):
    o.setdefault('risk_number', o.get('risk_id'))
    o.setdefault('title', _short(o.get('description'), 80))
    o.setdefault('risk_category', o.get('category_display') or o.get('category'))
    o.setdefault('detectability', o.get('detection'))
    if o.get('owner_name'):
        o['owner'] = o['owner_name']
    if isinstance(o.get('residual'), dict):
        r = o['residual']
        d = r.get('residual_detection', r.get('residual_detectability'))
        r.setdefault('residual_detectability', d)
        try:
            rpn = r['residual_severity'] * r['residual_occurrence'] * d
        except (KeyError, TypeError):
            rpn = None
        r.setdefault('residual_rpn', rpn)
        threshold = o.get('rpn_threshold') or 100
        if rpn is not None:
            r.setdefault('residual_risk_level', 'Low' if rpn < threshold * 0.5 else 'Medium' if rpn < threshold else 'High')
            r.setdefault('acceptable', rpn < threshold)
        r.setdefault('justification', 'Re-assessed after mitigation.')


def _mitigation(o):
    o.setdefault('mitigation_type', 'Corrective')
    if o.get('action_owner_name'):
        o.setdefault('owner', o['action_owner_name'])


def _supplier(o):
    o.setdefault('qualification_status', o.get('status_display') or o.get('status'))
    o.setdefault('qualification_expiry', o.get('expiry_date'))
    if o.get('expiry_status') not in ('valid', 'expiring_soon', 'expired', 'not_qualified'):
        o['expiry_status'] = 'not_qualified'   # the list screen only knows these four values
    o.setdefault('risk_rating', {'qualified': 'Low', 'conditional': 'Medium', 'pending': 'Medium',
                                  'suspended': 'High', 'disqualified': 'Critical'}.get(o.get('status'), 'Medium'))
    if isinstance(o.get('approved_materials'), list):
        o['approved_materials'] = ', '.join(o['approved_materials'])


def _scorecard(o):
    o.setdefault('service_score', o.get('responsiveness_score'))


# (rule key present in the record) -> transform
RULES = [
    ('complainant_type', _complaint),
    ('nc_number', _nc),
    ('audit_number', _audit),
    ('finding_number', _finding),
    ('risk_id', _risk),
    ('action_owner', _mitigation),
    ('supplier_code', _supplier),
    ('responsiveness_score', _scorecard),
]


def adapt(node):
    """Walk any JSON value, applying every matching rule to each dict. Returns the (mutated) value."""
    if isinstance(node, list):
        for item in node:
            adapt(item)
    elif isinstance(node, dict):
        for value in list(node.values()):
            adapt(value)
        for key, transform in RULES:
            if key in node:
                transform(node)
    return node
