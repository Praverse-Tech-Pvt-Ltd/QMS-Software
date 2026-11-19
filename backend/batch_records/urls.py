from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('mbr', views.MasterBatchRecordViewSet, basename='mbr')
router.register('bpr', views.BatchProductionRecordViewSet, basename='bpr')
router.register('excursions', views.ExcursionViewSet, basename='excursion')
router.register('risk-criteria', views.RiskCriterionViewSet, basename='risk-criterion')
router.register('corrections', views.StepCorrectionViewSet, basename='correction')

urlpatterns = [
    path('', include(router.urls)),
]
