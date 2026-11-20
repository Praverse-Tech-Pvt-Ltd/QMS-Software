"""
Role permissions for batch records (approved development decision #1).

  * Production and QA users create/edit drafts.
  * QA alone approves, with an authenticated electronic signature.
  * An author cannot approve the same version (checked in the view: needs the record).
  * Viewer (and any other role) is read-only.
  * Everything is also site-scoped (SiteScopedQuerysetMixin) and audited (history + AuditLog).

The role lists live here, in one place, so a change of policy is a one-line edit.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

QA_ROLES = ('QA', 'QA Executive', 'QA Manager', 'QA Head')   # 'QA' is the legacy name for QA Executive
MBR_AUTHOR_ROLES = ('Production',) + QA_ROLES
MBR_APPROVER_ROLES = QA_ROLES
RISK_CRITERIA_ROLES = ('QA Head',)   # who maintains the excursion risk criteria (approved: QA Head only)
# Regulatory Affairs confirms or overrides regulatory-trigger assessments (approved decisions #13). The role is
# deliberately NOT in MBR_AUTHOR_ROLES or QA_ROLES: it cannot create/edit/approve batch records, assess
# excursions or release batches. Sign-in users with this role can read what any signed-in user can read.
REGULATORY_ROLES = ('Regulatory Affairs',)
# Final approval that makes an approved MBR EFFECTIVE (approved decisions: QA approves, QA Head gives the final e-signed approval).
MBR_FINAL_APPROVER_ROLES = ('QA Head',)


def user_role(user):
    return getattr(user, 'role', '')


class IsMBRAuthor(BasePermission):
    """Production or QA user (any method)."""
    message = 'Only Production and QA users can create or edit batch records.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and user_role(request.user) in MBR_AUTHOR_ROLES)


class MBRAuthorOrReadOnly(IsMBRAuthor):
    """Any signed-in user may read; only authors may create/edit/delete."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return super().has_permission(request, view)


def can_approve(user):
    return user_role(user) in MBR_APPROVER_ROLES


class RiskCriteriaManagerOrReadOnly(BasePermission):
    """Anyone signed in may read the risk criteria; only QA Head may create, change or deactivate them."""
    message = 'Only the QA Head can maintain the excursion risk criteria.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user_role(request.user) in RISK_CRITERIA_ROLES


def is_regulatory(user):
    return user_role(user) in REGULATORY_ROLES


def can_make_effective(user):
    return user_role(user) in MBR_FINAL_APPROVER_ROLES
