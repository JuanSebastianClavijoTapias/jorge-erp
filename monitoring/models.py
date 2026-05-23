from django.db import models
from users.models import WorkerProfile
from production.models import Task

class WorkerPerformanceLog(models.Model):
    """
    High-frequency log capturing atomic updates from the production floor.
    Records events like barcode scans, unit completions, or state changes.
    Optimized with composite indexes for real-time dashboard calculations.
    """
    worker = models.ForeignKey(
        WorkerProfile,
        on_delete=models.CASCADE,
        related_name='performance_logs'
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='performance_logs'
    )
    
    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="Fecha y hora exacta del registro del evento."
    )
    
    quantity_produced = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=1.0000,
        help_text="Cantidad producida o procesada en esta acción."
    )
    defective_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=0.0000,
        help_text="Cantidad identificada como defectuosa/descarte."
    )
    execution_time_seconds = models.PositiveIntegerField(
        default=0,
        help_text="Duración en segundos empleada para completar esta unidad/lote."
    )
    
    # Event metadata (e.g. Scanned Serial Number, Station RFID)
    device_id = models.CharField(max_length=50, blank=True, null=True)
    metadata = models.JSONField(
        blank=True,
        null=True,
        help_text="Información extendida del escáner o máquina."
    )

    class Meta:
        verbose_name = "Registro de Desempeño"
        verbose_name_plural = "Registros de Desempeño"
        
        # High priority composite indexes to optimize live metrics dashboards
        indexes = [
            # Optimize fetching a worker's metrics within a specific time range
            models.Index(fields=['worker', 'timestamp']),
            
            # Optimize fetching all log activities for a specific task
            models.Index(fields=['task', 'timestamp']),
            
            # Optimize real-time performance queries filtering by timestamp
            models.Index(fields=['timestamp', 'quantity_produced', 'defective_quantity']),
        ]
        ordering = ['-timestamp']

    def __str__(self):
        return f"Log {self.worker.worker_code} - {self.timestamp} (Prod: {self.quantity_produced})"
