from django.db import models
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    """
    Custom user model supporting specific roles in the ERP system.
    """
    class Roles(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrador de Sistema'
        MANAGER = 'MANAGER', 'Gerente General'
        SUPERVISOR = 'SUPERVISOR', 'Supervisor de Planta'
        WORKER = 'WORKER', 'Operario de Producción'

    role = models.CharField(
        max_length=20,
        choices=Roles.choices,
        default=Roles.WORKER,
        help_text="Rol asignado dentro del sistema ERP."
    )
    phone_number = models.CharField(max_length=15, blank=True, null=True)

    class Meta:
        indexes = [
            models.Index(fields=['role']),
        ]

    def __str__(self):
        return f"{self.get_full_name()} ({self.role})"


class WorkerProfile(models.Model):
    """
    Profile specifically for production workers (role='WORKER').
    Contains denormalized metrics for direct query acceleration in dashboards.
    """
    class WorkerStatus(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Activo'
        ON_LEAVE = 'LEAVE', 'En Licencia'
        INACTIVE = 'INACTIVE', 'Inactivo'

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='worker_profile',
        limit_choices_to={'role': User.Roles.WORKER}
    )
    worker_code = models.CharField(
        max_length=20,
        unique=True,
        help_text="Código único de barra o RFID de identificación en planta."
    )
    hire_date = models.DateField(auto_now_add=True)
    status = models.CharField(
        max_length=15,
        choices=WorkerStatus.choices,
        default=WorkerStatus.ACTIVE
    )
    
    # Denormalized aggregate statistics (updated asynchronously via Celery jobs)
    # Essential to maintain maximum read performance on analytics screens.
    average_efficiency = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0.00,
        help_text="Porcentaje promedio de eficiencia histórica del operario."
    )
    total_completed_tasks = models.PositiveIntegerField(
        default=0,
        help_text="Cantidad histórica total de tareas de producción completadas."
    )
    average_defect_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0.00,
        help_text="Porcentaje promedio de productos defectuosos generados."
    )

    class Meta:
        verbose_name = "Perfil de Operario"
        verbose_name_plural = "Perfiles de Operarios"
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['worker_code']),
            models.Index(fields=['average_efficiency']),  # Faster ranking queries
        ]

    def __str__(self):
        return f"Operario {self.worker_code} - {self.user.get_full_name()}"
