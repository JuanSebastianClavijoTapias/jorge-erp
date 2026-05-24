import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone


@login_required
def overview(request):
    now = timezone.now()

    months = []
    for i in range(5, -1, -1):
        month = (now.month - i - 1) % 12 + 1
        names = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun',
                 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
        months.append(names[month - 1])

    summary = {
        'total_produced': 0,
        'revenue': 0,
        'oee': 0,
        'on_time': 0,
    }

    reports_list = [
        {'name': 'Producción mensual',    'description': 'Órdenes, unidades, OEE',       'color': 'blue'},
        {'name': 'Análisis financiero',   'description': 'P&L, cash flow, márgenes',      'color': 'green'},
        {'name': 'Inventario valorizado', 'description': 'Stock actual y movimientos',     'color': 'yellow'},
        {'name': 'Desempeño de personal', 'description': 'Eficiencia y tasa de defectos',  'color': 'orange'},
        {'name': 'Ventas y clientes',     'description': 'Pedidos, facturación, CxC',      'color': 'blue'},
        {'name': 'Compras y proveedores', 'description': 'OC, CxP, lead times',            'color': 'red'},
    ]

    return render(request, 'reports/overview.html', {
        'summary': summary,
        'reports_list': reports_list,
        'chart_months': json.dumps(months),
        'chart_production': json.dumps([0] * 6),
        'chart_sales': json.dumps([0] * 6),
        'chart_defects': json.dumps([0] * 6),
    })
