import uuid

from django.db import models


class Workspace(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    chat_log = models.JSONField(default=list)
    owner = models.CharField(max_length=64, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class SimulationModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, related_name="models", on_delete=models.CASCADE)
    schema_version = models.CharField(max_length=20)
    model_version = models.PositiveIntegerField(default=1)
    model_json = models.JSONField()
    source_description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-model_version"]


class Scenario(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    model = models.ForeignKey(SimulationModel, related_name="scenarios", on_delete=models.CASCADE)
    name = models.CharField(max_length=200)
    parent_scenario = models.ForeignKey("self", null=True, blank=True,
                                        related_name="children", on_delete=models.SET_NULL)
    overrides_json = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)


class SimulationRun(models.Model):
    STATUS_CHOICES = [("completed", "completed"), ("failed", "failed"), ("truncated", "truncated")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scenario = models.ForeignKey(Scenario, related_name="runs", on_delete=models.CASCADE)
    model_version = models.PositiveIntegerField()
    engine_version = models.CharField(max_length=20)
    seed = models.PositiveIntegerField(default=42)
    configuration = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed")
    results = models.JSONField(default=dict)
    warnings = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Interaction(models.Model):
    INPUT_TYPES = [("text", "text"), ("voice", "voice"), ("gesture", "gesture")]
    STATUSES = [("proposed", "proposed"), ("applied", "applied"),
                ("rejected", "rejected"), ("failed", "failed")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, related_name="interactions", on_delete=models.CASCADE)
    input_type = models.CharField(max_length=10, choices=INPUT_TYPES, default="text")
    content = models.TextField()
    proposed_action = models.JSONField(default=dict)
    action_status = models.CharField(max_length=20, choices=STATUSES, default="proposed")
    created_at = models.DateTimeField(auto_now_add=True)
