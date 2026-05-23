from django.db import models
from products.models import Product
from users.models import WorkerProfile

class ProductionLine(models.Model):
    """
    Physical or logical production lines/cells in the manufacturing plant.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    capacity_per_hour = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Capacidad estimada en unidades estándar por hora."
    )

    class Meta:
        verbose_name = "Línea de Producción"
        verbose_name_plural = "Líneas de Producción"

    def __str__(self):
        return self.name


class ProductionOrder(models.Model):
    """
    Manufacturing orders triggered by sale demand or stock forecasts.
    """
    class OrderStatus(models.TextChoices):
        PLANNED = 'PLANNED', 'Planificada'
        IN_PROGRESS = 'RUNNING', 'En Proceso'
        ON_HOLD = 'HOLD', 'Detenida'
        COMPLETED = 'FINISHED', 'Completada'
        CANCELLED = 'CANCELLED', 'Cancelada'

    order_number = models.CharField(
        max_length=50,
        unique=True,
        help_text="Código único de la orden de producción."
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='production_orders'
    )
    quantity_to_produce = models.DecimalField(max_digits=12, decimal_places=4)
    quantity_produced = models.DecimalField(max_digits=12, decimal_places=4, default=0.0000)
    
    status = models.CharField(
        max_length=15,
        choices=OrderStatus.choices,
        default=OrderStatus.PLANNED
    )
    
    production_line = models.ForeignKey(
        ProductionLine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders'
    )
    
    planned_start = models.DateTimeField()
    planned_end = models.DateTimeField()
    actual_start = models.DateTimeField(null=True, blank=True)
    actual_end = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Orden de Producción"
        verbose_name_plural = "Órdenes de Producción"
        indexes = [
            models.Index(fields=['order_number']),
            models.Index(fields=['status']),
            models.Index(fields=['planned_start', 'planned_end']),
        ]

    def __str__(self):
        return f"{self.order_number} - {self.product.sku} ({self.get_status_display()})"


class Operation(models.Model):
    """
    A specific process stage/step (e.g., Assembly, Painting, Quality Assurance) 
    that belongs to a production order.
    """
    class OperationStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pendiente'
        IN_PROGRESS = 'RUNNING', 'En Proceso'
        COMPLETED = 'FINISHED', 'Completada'
        BLOCKED = 'BLOCKED', 'Bloqueada'

    production_order = models.ForeignKey(
        ProductionOrder,
        on_delete=models.CASCADE,
        related_name='operations'
    )
    name = models.CharField(max_length=100, help_text="Nombre de la etapa (ej. Corte, Ensamble)")
    sequence_order = models.PositiveIntegerField(
        help_text="Orden secuencial en la ejecución (ej. 1, 2, 3)"
    )
    status = models.CharField(
        max_length=15,
        choices=OperationStatus.choices,
        default=OperationStatus.PENDING
    )
    
    estimated_duration_minutes = models.PositiveIntegerField(default=0)
    actual_duration_minutes = models.PositiveIntegerField(default=0, blank=True)

    class Meta:
        verbose_name = "Operación de Producción"
        verbose_name_plural = "Operaciones de Producción"
        unique_together = ('production_order', 'sequence_order')
        ordering = ['production_order', 'sequence_order']
        indexes = [
            models.Index(fields=['production_order', 'status']),
        ]

    def __str__(self):
        return f"{self.production_order.order_number} # {self.sequence_order}: {self.name}"


class Task(models.Model):
    """
    Atomic job within an operation, assigned to a specific worker.
    """
    class TaskStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pendiente'
        IN_PROGRESS = 'RUNNING', 'En Proceso'
        PAUSED = 'PAUSED', 'Pausada'
        COMPLETED = 'FINISHED', 'Completada'
        FAILED = 'FAILED', 'Rechazada/Descarte'

    operation = models.ForeignKey(
        Operation,
        on_delete=models.CASCADE,
        related_name='tasks'
    )
    name = models.CharField(max_length=150)
    status = models.CharField(
        max_length=15,
        choices=TaskStatus.choices,
        default=TaskStatus.PENDING
    )
    target_quantity = models.DecimalField(max_digits=12, decimal_places=4)
    completed_quantity = models.DecimalField(max_digits=12, decimal_places=4, default=0.0000)
    defective_quantity = models.DecimalField(max_digits=12, decimal_places=4, default=0.0000)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Tarea de Operario"
        verbose_name_plural = "Tareas de Operarios"
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['operation']),
        ]

    def __str__(self):
        return f"Tarea {self.name} en {self.operation.name}"


class WorkerAssignment(models.Model):
    """
    Tracks which worker is working on which production line and task in real-time.
    Used to calculate utilization and live line metrics.
    """
    worker = models.ForeignKey(
        WorkerProfile,
        on_delete=models.PROTECT,
        related_name='assignments'
    )
    production_line = models.ForeignKey(
        ProductionLine,
        on_delete=models.PROTECT,
        related_name='worker_assignments'
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='worker_assignments'
    )
    
    assigned_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(
        default=True,
        help_text="Indica si el operario se encuentra actualmente activo en esta estación."
    )

    class Meta:
        verbose_name = "Asignación de Operario"
        verbose_name_plural = "Asignaciones de Operarios"
        indexes = [
            models.Index(fields=['is_active', 'worker']),
            models.Index(fields=['is_active', 'production_line']),
            models.Index(fields=['is_active', 'task']),
        ]

    def __str__(self):
        status_str = "Activo" if self.is_active else "Liberado"
        return f"{self.worker.worker_code} en {self.production_line.name} ({status_str})"
