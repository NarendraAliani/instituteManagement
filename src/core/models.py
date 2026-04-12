import uuid
from django.db import models

class BaseTenantModel(models.Model):
    """
    Abstract Base Model that enforces multi-tenancy.
    All models must inherit from this unless they are global (like Institute itself).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institute = models.ForeignKey('institutes.Institute', on_delete=models.CASCADE, related_name='%(class)s_records')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
