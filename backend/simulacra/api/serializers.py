from rest_framework import serializers

from simulacra.models import Interaction, Scenario, SimulationModel, SimulationRun, Workspace


class WorkspaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ["id", "name", "description", "chat_log", "owner",
                  "created_at", "updated_at"]
        read_only_fields = ["owner"]


class SimulationModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationModel
        fields = ["id", "workspace", "schema_version", "model_version",
                  "model_json", "source_description", "created_at"]
        read_only_fields = ["id", "schema_version", "model_version", "created_at"]


class ScenarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Scenario
        fields = ["id", "model", "name", "parent_scenario", "overrides_json",
                  "revision", "created_at"]
        read_only_fields = ["id", "revision", "created_at"]


class SimulationRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationRun
        fields = ["id", "scenario", "model_version", "engine_version", "seed",
                  "configuration", "status", "results", "warnings", "created_at"]
        read_only_fields = fields


class InteractionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interaction
        fields = ["id", "workspace", "input_type", "content", "proposed_action",
                  "action_status", "created_at"]
        read_only_fields = ["id", "created_at"]
