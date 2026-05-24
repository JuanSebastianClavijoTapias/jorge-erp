import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone


@login_required
def overview(request):
    now = timezone.now()

    # Placeholder financial data — replace with real models when available
    financials = {
        'revenue': 0,
        'revenue_growth': 0,
        'costs': 0,
        'costs_growth': 0,
        'margin': 0,
        'receivables': 0,
        'overdue_count': 0,
    }

    # Last 6 months labels
    months = []
    for i in range(5, -1, -1):
        month = (now.month - i - 1) % 12 + 1
        names = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun',
                 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
        months.append(names[month - 1])

    chart_revenues = [0] * 6
    chart_costs = [0] * 6

    # Last 8 weeks labels
    weeks = [f'S{i}' for i in range(1, 9)]
    chart_cash_in = [0] * 8
    chart_cash_out = [0] * 8

    # P&L placeholder rows
    pl_rows = [
        {'label': 'INGRESOS',           'is_section': True,  'is_total': False, 'current': None,  'previous': None,  'change': None},
        {'label': 'Ventas netas',        'is_section': False, 'is_total': False, 'current': 0,     'previous': 0,     'change': 0},
        {'label': 'Otros ingresos',      'is_section': False, 'is_total': False, 'current': 0,     'previous': 0,     'change': 0},
        {'label': 'Total ingresos',      'is_section': False, 'is_total': True,  'current': 0,     'previous': 0,     'change': 0},
        {'label': 'COSTOS',              'is_section': True,  'is_total': False, 'current': None,  'previous': None,  'change': None},
        {'label': 'Costo de ventas',     'is_section': False, 'is_total': False, 'current': 0,     'previous': 0,     'change': 0},
        {'label': 'Gastos operativos',   'is_section': False, 'is_total': False, 'current': 0,     'previous': 0,     'change': 0},
        {'label': 'Gastos de personal',  'is_section': False, 'is_total': False, 'current': 0,     'previous': 0,     'change': 0},
        {'label': 'Total costos',        'is_section': False, 'is_total': True,  'current': 0,     'previous': 0,     'change': 0},
        {'label': 'UTILIDAD BRUTA',      'is_section': False, 'is_total': True,  'current': 0,     'previous': 0,     'change': 0},
    ]

    return render(request, 'finance/overview.html', {
        'financials': financials,
        'pl_rows': pl_rows,
        'chart_months': json.dumps(months),
        'chart_revenues': json.dumps(chart_revenues),
        'chart_costs': json.dumps(chart_costs),
        'chart_weeks': json.dumps(weeks),
        'chart_cash_in': json.dumps(chart_cash_in),
        'chart_cash_out': json.dumps(chart_cash_out),
    })
