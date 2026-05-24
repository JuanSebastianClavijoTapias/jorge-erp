from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Proveedor


@login_required
def list_proveedores(request):
    categoria = request.GET.get('categoria', '')
    query = request.GET.get('q', '')

    proveedores = Proveedor.objects.all()
    if categoria:
        proveedores = proveedores.filter(categoria=categoria)
    if query:
        proveedores = proveedores.filter(nombre__icontains=query)

    stats = {
        'total': Proveedor.objects.count(),
        'activos': Proveedor.objects.filter(is_active=True).count(),
        'inactivos': Proveedor.objects.filter(is_active=False).count(),
    }

    return render(request, 'suppliers/list.html', {
        'proveedores': proveedores,
        'stats': stats,
        'categorias': Proveedor.Categoria.choices,
        'categoria_sel': categoria,
        'query': query,
    })
