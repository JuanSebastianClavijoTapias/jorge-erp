from django.db import models


class Gasto(models.Model):
    class Categoria(models.TextChoices):
        MATERIAL = 'MAT', 'Materiales'
        SERVICIO = 'SRV', 'Servicios'
        PERSONAL = 'PER', 'Personal'
        UTILIDADES = 'UTL', 'Utilidades'
        EQUIPAMIENTO = 'EQP', 'Equipamiento'
        OTRO = 'OTR', 'Otro'

    class Estado(models.TextChoices):
        PENDIENTE = 'PEND', 'Pendiente'
        PAGADO = 'PAID', 'Pagado'
        CANCELADO = 'CANC', 'Cancelado'

    descripcion = models.CharField(max_length=255)
    categoria = models.CharField(max_length=3, choices=Categoria.choices, default=Categoria.OTRO)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    fecha = models.DateField()
    estado = models.CharField(max_length=4, choices=Estado.choices, default=Estado.PENDIENTE)
    proveedor_nombre = models.CharField(max_length=200, blank=True)
    notas = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha', '-creado_en']
        verbose_name = 'Gasto'
        verbose_name_plural = 'Gastos'

    def __str__(self):
        return f'{self.descripcion} — ${self.monto}'
