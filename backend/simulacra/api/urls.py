from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("workspaces", views.WorkspaceViewSet)
router.register("models", views.ModelViewSet)
router.register("scenarios", views.ScenarioViewSet)
router.register("runs", views.RunViewSet, basename="run")

urlpatterns = [
    path("generate-model/", views.GenerateModelView.as_view()),
    path("compare/", views.CompareView.as_view()),
    path("assistant/interpret/", views.AssistantInterpretView.as_view()),
    path("assistant/explain/", views.AssistantExplainView.as_view()),
    path("", include(router.urls)),
]
