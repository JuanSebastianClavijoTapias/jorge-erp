from django.db import models
from django.core.exceptions import ValidationError

class Product(models.Model):
    """
    Core Product definition. Supports Raw Materials, Intermediate sub-assemblies, and Finished goods.
    """
    class ProductType(models.TextChoices):
        RAW_MATERIAL = 'RAW', 'Materia Prima'
        INTERMEDIATE = 'INT', 'Producto Semielaborado'
        FINISHED = 'FIN', 'Producto Terminado'

    class UnitOfMeasure(models.TextChoices):
        UNITS = 'UNIT', 'Unidades'
        KILOGRAMS = 'KG', 'Kilogramos'
        LITERS = 'L', 'Litros'
        METERS = 'M', 'Metros'

    sku = models.CharField(
        max_length=50,
        unique=True,
        help_text="Stock Keeping Unit. Código único identificador de producto."
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    product_type = models.CharField(
        max_length=10,
        choices=ProductType.choices,
        default=ProductType.FINISHED
    )
    uom = models.CharField(
        max_length=10,
        choices=UnitOfMeasure.choices,
        default=UnitOfMeasure.UNITS,
        verbose_name="Unidad de Medida"
    )
    
    # Financial metrics
    cost = models.DecimalField(max_digits=12, decimal_places=4, default=0.0000)
    price = models.DecimalField(max_digits=12, decimal_places=4, default=0.0000)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        indexes = [
            models.Index(fields=['sku']),
            models.Index(fields=['product_type']),
            models.Index(fields=['name']),
        ]

    def __str__(self):
        return f"[{self.sku}] {self.name}"


class BillOfMaterials(models.Model):
    """
    Recipe/Structure definition for complex manufacturing.
    Defines the list of components needed to manufacture a Product.
    """
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='boms',
        limit_choices_to={'product_type__in': [Product.ProductType.FINISHED, Product.ProductType.INTERMEDIATE]},
        help_text="El producto final o sub-ensamble que se obtiene con esta receta."
    )
    version = models.CharField(max_length=20, default="1.0")
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(
        default=True,
        help_text="Determina si esta versión de BOM es la activa por defecto."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Lista de Materiales (BOM)"
        verbose_name_plural = "Listas de Materiales (BOM)"
        unique_together = ('product', 'version')
        indexes = [
            models.Index(fields=['product', 'is_active']),
        ]

    def clean(self):
        # Prevent multiple active BOMs for the same product
        if self.is_active:
            active_boms = BillOfMaterials.objects.filter(product=self.product, is_active=True)
            if self.pk:
                active_boms = active_boms.exclude(pk=self.pk)
            if active_boms.exists():
                raise ValidationError("Ya existe una versión activa de la lista de materiales para este producto.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"BOM {self.product.sku} - v{self.version} {'(Activo)' if self.is_active else ''}"


class BOMItem(models.Model):
    """
    Individual raw material/component required in a specific Bill of Materials.
    """
    bom = models.ForeignKey(
        BillOfMaterials,
        on_delete=models.CASCADE,
        related_name='components'
    )
    component = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='used_in_boms',
        help_text="Componente o materia prima requerido."
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text="Cantidad requerida del componente para producir una unidad del producto BOM."
    )

    class Meta:
        verbose_name = "Componente de BOM"
        verbose_name_plural = "Componentes de BOM"
        unique_together = ('bom', 'component')

    def __str__(self):
        return f"{self.quantity} x {self.component.sku} en {self.bom}"


class InventoryStock(models.Model):
    """
    Real-time warehouse stock tracking. Optimized for quick reserve updates.
    """
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name='stock'
    )
    warehouse_location = models.CharField(max_length=100, default="MAIN-WH")
    
    quantity_on_hand = models.DecimalField(
        max_digits=15,
        decimal_places=4,
        default=0.0000,
        help_text="Cantidad física real en el almacén."
    )
    quantity_reserved = models.DecimalField(
        max_digits=15,
        decimal_places=4,
        default=0.0000,
        help_text="Cantidad reservada para órdenes de producción en proceso."
    )
    safety_stock = models.DecimalField(
        max_digits=15,
        decimal_places=4,
        default=0.0000,
        help_text="Mínimo nivel de stock aceptado antes de disparar reabastecimiento."
    )

    @property
    def quantity_available(self):
        """
        Quantity available for allocation.
        """
        return self.quantity_on_hand - self.quantity_reserved

    class Meta:
        verbose_name = "Stock de Inventario"
        verbose_name_plural = "Stocks de Inventario"
        indexes = [
            models.Index(fields=['warehouse_location']),
        ]

    def __str__(self):
        return f"Stock {self.product.sku}: {self.quantity_on_hand} (Disp: {self.quantity_available})"
