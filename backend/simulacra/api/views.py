"""API views. Gemini proposes; validation and the engine decide."""
from __future__ import annotations

import json

from django.shortcuts import get_object_or_404
from pydantic import ValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from simulacra.engine.stockflow import run_model
from simulacra.gemini import client as gemini
from simulacra.models import Interaction, Scenario, SimulationModel, SimulationRun, Workspace
from simulacra.schema.model import SCHEMA_VERSION, SimModel
from simulacra.validation.validators import validate_model

from .serializers import (InteractionSerializer, ScenarioSerializer,
                          SimulationModelSerializer, SimulationRunSerializer,
                          WorkspaceSerializer)


def _owner(request) -> str:
    """Anonymous per-browser owner id sent by the frontend."""
    return (request.headers.get("X-Simulacra-Client") or "anonymous")[:64]


def _owners(request) -> list[str]:
    """Owner ids visible to this request: own + legacy unowned rows."""
    return [_owner(request), ""]


class WorkspaceViewSet(viewsets.ModelViewSet):
    queryset = Workspace.objects.all()
    serializer_class = WorkspaceSerializer

    def get_queryset(self):
        return Workspace.objects.filter(owner__in=_owners(self.request))

    def perform_create(self, serializer):
        serializer.save(owner=_owner(self.request))

    @action(detail=True, methods=["get"])
    def state(self, request, pk=None):
        """Full restorable state: workspace + latest models + scenarios + runs."""
        ws = self.get_object()
        models = ws.models.order_by("-model_version")[:20]
        model_ids = [m.id for m in models]
        scenarios = (Scenario.objects.filter(model_id__in=model_ids)
                     .select_related("model").prefetch_related("runs")
                     .order_by("-created_at")[:50])
        return Response({
            "workspace": WorkspaceSerializer(ws).data,
            "models": SimulationModelSerializer(models, many=True).data,
            "scenarios": [{
                **ScenarioSerializer(s).data,
                "runs": SimulationRunSerializer(s.runs.all()[:10], many=True).data,
            } for s in scenarios],
        })


class ModelViewSet(viewsets.ModelViewSet):
    queryset = SimulationModel.objects.select_related("workspace").all()
    serializer_class = SimulationModelSerializer

    def get_queryset(self):
        return (SimulationModel.objects
                .select_related("workspace")
                .filter(workspace__owner__in=_owners(self.request)))

    def perform_create(self, serializer):
        workspace = serializer.validated_data["workspace"]
        if workspace.owner not in _owners(self.request):
            raise PermissionDenied("workspace not owned by this client")
        latest = workspace.models.order_by("-model_version").first()
        version = (latest.model_version + 1) if latest else 1
        serializer.save(schema_version=SCHEMA_VERSION, model_version=version)

    @action(detail=True, methods=["post"])
    def validate(self, request, pk=None):
        record = self.get_object()
        try:
            model = SimModel.model_validate(record.model_json)
        except ValidationError as e:
            return Response({"valid": False, "errors": e.errors()},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        result = validate_model(model)
        return Response({"valid": result.valid, "errors": result.errors()})

    @action(detail=True, methods=["post"])
    def patch(self, request, pk=None):
        """Apply a Gemini-proposed patch after re-validation. Creates new version."""
        record = self.get_object()
        instruction = request.data.get("instruction", "")
        if not instruction:
            return Response({"error": "instruction is required"},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            ops = gemini.propose_patch(record.model_json, instruction)
        except Exception as e:
            return Response({"error": f"patch proposal failed: {e}"},
                            status=status.HTTP_502_BAD_GATEWAY)
        patched = gemini.apply_patch(record.model_json, ops.get("operations", []))
        try:
            new_model = SimModel.model_validate(patched)
        except ValidationError as e:
            return Response({"error": "patched model failed schema validation",
                             "details": e.errors()},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        result = validate_model(new_model)
        if not result.valid:
            return Response({"error": "patched model failed semantic/execution validation",
                             "issues": result.errors()},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        new_record = SimulationModel.objects.create(
            workspace=record.workspace,
            schema_version=SCHEMA_VERSION,
            model_version=record.model_version + 1,
            model_json=patched,
            source_description=f"patch of v{record.model_version}: {instruction}",
        )
        return Response(SimulationModelSerializer(new_record).data,
                        status=status.HTTP_201_CREATED)


class GenerateModelView(APIView):
    """NL description -> Gemini -> validated SimModel -> persisted."""
    throttle_scope = "expensive"

    def post(self, request):
        description = request.data.get("description", "").strip()
        answers = request.data.get("answers") or []
        workspace_id = request.data.get("workspace")
        if not description:
            return Response({"error": "description is required"},
                            status=status.HTTP_400_BAD_REQUEST)
        if not workspace_id:
            return Response({"error": "workspace is required"},
                            status=status.HTTP_400_BAD_REQUEST)
        workspace = get_object_or_404(
            Workspace, pk=workspace_id, owner__in=_owners(request))

        model, questions, err = gemini.generate_model(description, answers)
        if model is None:
            return Response({"error": err or "generation failed",
                             "questions": questions},
                            status=status.HTTP_502_BAD_GATEWAY)

        vresult = validate_model(model)
        latest = workspace.models.order_by("-model_version").first()
        version = (latest.model_version + 1) if latest else 1
        record = SimulationModel.objects.create(
            workspace=workspace, schema_version=SCHEMA_VERSION,
            model_version=version, model_json=model.model_dump(),
            source_description=description,
        )
        placeholder = {"", "untitled", "untitled simulation", "new workspace"}
        if (workspace.name.strip().lower() in placeholder
                or workspace.name.startswith("Simulation ")):
            workspace.name = (model.name or description).strip()[:80]
            workspace.save(update_fields=["name", "updated_at"])
        return Response({
            "model": SimulationModelSerializer(record).data,
            "workspace": WorkspaceSerializer(workspace).data,
            "valid": vresult.valid,
            "issues": vresult.errors(),
            "questions": questions,
        }, status=status.HTTP_201_CREATED)


class ScenarioViewSet(viewsets.ModelViewSet):
    queryset = Scenario.objects.select_related("model").all()
    serializer_class = ScenarioSerializer

    def get_queryset(self):
        return (Scenario.objects.select_related("model")
                .filter(model__workspace__owner__in=_owners(self.request)))

    def perform_create(self, serializer):
        model = serializer.validated_data["model"]
        if model.workspace.owner not in _owners(self.request):
            raise PermissionDenied("model not owned by this client")
        latest = model.scenarios.order_by("-revision").first()
        serializer.save(revision=(latest.revision + 1) if latest else 1)


class RunViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SimulationRun.objects.select_related("scenario__model").all()
    serializer_class = SimulationRunSerializer

    def get_queryset(self):
        return (SimulationRun.objects.select_related("scenario__model")
                .filter(scenario__model__workspace__owner__in=_owners(self.request)))

    def create(self, request, *args, **kwargs):
        scenario_id = request.data.get("scenario")
        seed = int(request.data.get("seed", 42))
        scenario = get_object_or_404(
            Scenario.objects.select_related("model"), pk=scenario_id,
            model__workspace__owner__in=_owners(request))
        try:
            model = SimModel.model_validate(scenario.model.model_json)
        except ValidationError as e:
            return Response({"error": "stored model is invalid", "details": e.errors()},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        vresult = validate_model(model)
        if not vresult.valid:
            return Response({"error": "model failed validation",
                             "issues": vresult.errors()},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        if model.simulation_type == "state_transition":
            return Response({"error": "simulation_type 'state_transition' is not yet executable"},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        result = run_model(model, scenario.overrides_json, seed=seed)

        # report which override keys actually matched model elements
        known_ids = ({e.id for e in model.entities}
                     | {r.id for r in model.resources}
                     | {v.id for v in model.variables})
        ignored = [k for k in scenario.overrides_json
                   if str(k).split(".")[0] not in known_ids]

        run = SimulationRun.objects.create(
            scenario=scenario, model_version=scenario.model.model_version,
            engine_version=result.engine_version, seed=seed,
            configuration=request.data.get("configuration", {}),
            status=result.status if result.status != "completed_with_pending" else "completed",
            results={"metrics": result.metrics, "timeline": result.timeline,
                     "ignored_overrides": ignored},
            warnings=result.warnings + (
                [f"ignored overrides (no matching element): {', '.join(ignored)}"]
                if ignored else []),
        )
        return Response(SimulationRunSerializer(run).data, status=status.HTTP_201_CREATED)


class CompareView(APIView):
    def post(self, request):
        run_ids = request.data.get("run_ids", [])
        runs = list(SimulationRun.objects.filter(pk__in=run_ids)
                    .select_related("scenario__model"))
        if len(runs) < 2:
            return Response({"error": "at least two run_ids required"},
                            status=status.HTTP_400_BAD_REQUEST)
        comparison = []
        for run in runs:
            comparison.append({
                "run_id": str(run.id),
                "scenario": run.scenario.name,
                "overrides": run.scenario.overrides_json,
                "metrics": run.results.get("metrics", {}),
            })
        # diff metrics across runs
        keys = set().union(*(set(c["metrics"]) for c in comparison))
        diffs = {}
        baseline = comparison[0]["metrics"]
        for k in sorted(keys):
            vals = [c["metrics"].get(k) for c in comparison]
            if len(set(map(str, vals))) > 1:
                diffs[k] = {"baseline": baseline.get(k), "values": vals}
        return Response({"runs": comparison, "diffs": diffs})


class AssistantInterpretView(APIView):
    """Natural-language command -> proposed patch (not applied)."""
    throttle_scope = "expensive"

    def post(self, request):
        model_id = request.data.get("model")
        instruction = request.data.get("instruction", "").strip()
        input_type = request.data.get("input_type", "text")
        if not model_id or not instruction:
            return Response({"error": "model and instruction are required"},
                            status=status.HTTP_400_BAD_REQUEST)
        record = get_object_or_404(
            SimulationModel.objects.select_related("workspace"), pk=model_id,
            workspace__owner__in=_owners(request))
        try:
            ops = gemini.propose_patch(record.model_json, instruction)
        except Exception as e:
            return Response({"error": f"interpretation failed: {e}"},
                            status=status.HTTP_502_BAD_GATEWAY)
        patched = gemini.apply_patch(record.model_json, ops.get("operations", []))
        try:
            new_model = SimModel.model_validate(patched)
            vresult = validate_model(new_model)
            valid = vresult.valid
            issues = vresult.errors()
        except ValidationError as e:
            valid = False
            issues = e.errors()
        interaction = Interaction.objects.create(
            workspace=record.workspace, input_type=input_type,
            content=instruction,
            proposed_action={"operations": ops.get("operations", []), "patched_model": patched},
            action_status="proposed",
        )
        return Response({"interaction_id": str(interaction.id), "valid": valid,
                         "issues": issues,
                         "operations": ops.get("operations", []),
                         "patched_model": patched if valid else None})


class AssistantExplainView(APIView):
    throttle_scope = "expensive"

    def post(self, request):
        run_id = request.data.get("run")
        run = get_object_or_404(
            SimulationRun.objects.select_related("scenario__model"), pk=run_id,
            scenario__model__workspace__owner__in=_owners(request))
        model = run.scenario.model.model_json
        summary = {
            "name": model.get("name"), "domain": model.get("domain"),
            "entities": [e.get("name") for e in model.get("entities", [])],
            "resources": [r.get("name") for r in model.get("resources", [])],
            "assumptions": model.get("assumptions", []),
        }
        text = gemini.explain_result(summary, run.results.get("metrics", {}), run.warnings)
        return Response({"explanation": text})
