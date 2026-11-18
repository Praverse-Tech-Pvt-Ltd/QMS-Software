from django.db import IntegrityError, transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import MasterBatchRecord, BatchProductionRecord
from .serializers import MasterBatchRecordSerializer, BatchProductionRecordSerializer
from shared.workflow import transition
from shared.site_scoping import SiteScopedQuerysetMixin


class MasterBatchRecordViewSet(SiteScopedQuerysetMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = MasterBatchRecordSerializer

    def get_queryset(self):
        qs = MasterBatchRecord.objects.filter(is_active=True)
        return self.scope_by_site(qs)

    def perform_create(self, serializer):
        # Golden rules 5 and 6: the server decides who and which site; the browser never does.
        user = self.request.user
        site = getattr(user, 'site', None)
        data = serializer.validated_data
        msg = {'version': ['An MBR with this product and version already exists.']}
        if MasterBatchRecord.objects.filter(site=site, product=data['product'], version=data['version']).exists():
            raise ValidationError(msg)
        try:
            with transaction.atomic():
                serializer.save(created_by=user, modified_by=user, site=site)
        except IntegrityError:
            raise ValidationError(msg)  # lost a race with a concurrent create

    @action(detail=True, methods=['post'], url_path='transition')
    def do_transition(self, request, pk=None):
        mbr = self.get_object()
        action_name = request.data.get('action')
        reason = request.data.get('reason', '')
        esig_password = request.data.get('esig_password')
        try:
            transition(mbr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(MasterBatchRecordSerializer(mbr).data)


class BatchProductionRecordViewSet(SiteScopedQuerysetMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = BatchProductionRecordSerializer

    def get_queryset(self):
        qs = BatchProductionRecord.objects.filter(is_active=True)
        return self.scope_by_site(qs)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, modified_by=self.request.user)

    @action(detail=True, methods=['post'], url_path='transition')
    def do_transition(self, request, pk=None):
        bpr = self.get_object()
        action_name = request.data.get('action')
        reason = request.data.get('reason', '')
        esig_password = request.data.get('esig_password')
        try:
            transition(bpr, action_name, request.user, reason, esig_password)
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        return Response(BatchProductionRecordSerializer(bpr).data)
