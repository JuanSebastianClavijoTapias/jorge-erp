from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count
from django.utils import timezone
from datetime import timedelta
from .models import Gasto


@login_required
def list_gastos(request):
    now = timezone.now()
    mes_inicio = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    gastos = Gasto.objects.all()

    # Filtros GET
    categoria = request.GET.get('categoria', '')
    estado = request.GET.get('estado', '')
    if categoria:
        gastos = gastos.filter(categoria=categoria)
    if estado:
        gastos = gastos.filter(estado=estado)

    agg = Gasto.objects.aggregate(
        total_pendiente=Sum('monto', filter=__import__('django.db.models', fromlist=['Q']).Q(estado='PEND')),
        total_mes=Sum('monto', filter=__import__('django.db.models', fromlist=['Q']).Q(fecha__gte=mes_inicio)),
        total_pagado=Sum('monto', filter=__import__('django.db.models', fromlist=['Q']).Q(estado='PAID')),
    )

    stats = {
        'total_gastos': gastos.count(),
        'pendiente_pago': agg['total_pendiente'] or 0,
        'gasto_mes': agg['total_mes'] or 0,
        'total_pagado': agg['total_pagado'] or 0,
    }

    return render(request, 'purchases/list.html', {
        'stats': stats,
        'gastos': gastos,
        'categorias': Gasto.Categoria.choices,
        'estados': Gasto.Estado.choices,
        'categoria_sel': categoria,
        'estado_sel': estado,
    })
