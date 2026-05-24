from django.db import models


class Proveedor(models.Model):
    class Categoria(models.TextChoices):
        MATERIALES = 'MAT', 'Materiales'
        SERVICIOS = 'SRV', 'Servicios'
        TECNOLOGIA = 'TEC', 'Tecnología'
        LOGISTICA = 'LOG', 'Logística'
        OTRO = 'OTR', 'Otro'

    nombre = models.CharField(max_length=200)
    nit = models.CharField(max_length=30, blank=True, verbose_name='NIT / RUC')
    contacto = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    direccion = models.TextField(blank=True)
    categoria = models.CharField(
        max_length=3, choices=Categoria.choices, default=Categoria.OTRO
    )
    is_active = models.BooleanField(default=True)
    notas = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'

    def __str__(self):
        return self.nombre
