from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('outputs', views.AiOutputRecordViewSet, basename='ai-output')
router.register('reviews', views.AiReviewViewSet, basename='ai-review')

urlpatterns = [
    path('', include(router.urls)),
]
