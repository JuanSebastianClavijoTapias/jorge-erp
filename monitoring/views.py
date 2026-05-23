import json
from django.shortcuts import render
from django.utils import timezone
from datetime import timedelta
from django.db.models import Sum

from production.models import ProductionOrder, WorkerAssignment
from monitoring.models import WorkerPerformanceLog


def dashboard(request):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # ── KPI stats ──────────────────────────────────────────
    active_orders = ProductionOrder.objects.filter(status='RUNNING').count()
    total_orders  = ProductionOrder.objects.count()
    active_workers = WorkerAssignment.objects.filter(is_active=True).count()

    logs_today = WorkerPerformanceLog.objects.filter(
        timestamp__gte=today_start
    ).aggregate(
        total=Sum('quantity_produced'),
        defects=Sum('defective_quantity')
    )
    units_today  = logs_today['total'] or 0
    defects_today = logs_today['defects'] or 0
    defect_rate  = round((defects_today / units_today * 100), 1) if units_today > 0 else 0.0

    # ── Bar chart: producción por hora (últimas 8 horas) ───
    chart_hours = []
    chart_units = []
    for i in range(7, -1, -1):
        slot_start = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=i)
        slot_end   = slot_start + timedelta(hours=1)
        count = WorkerPerformanceLog.objects.filter(
            timestamp__gte=slot_start,
            timestamp__lt=slot_end
        ).aggregate(total=Sum('quantity_produced'))['total'] or 0
        chart_hours.append(slot_start.strftime('%H:00'))
        chart_units.append(float(count))

    # ── Donut chart: órdenes por estado ───────────────────
    status_map = [
        ('PLANNED',   'Planificadas'),
        ('RUNNING',   'En proceso'),
        ('HOLD',      'Detenidas'),
        ('FINISHED',  'Completadas'),
        ('CANCELLED', 'Canceladas'),
    ]
    status_labels = []
    status_data   = []
    for code, label in status_map:
        cnt = ProductionOrder.objects.filter(status=code).count()
        if cnt > 0:
            status_labels.append(label)
            status_data.append(cnt)

    if not status_data:
        status_labels = ['Sin datos']
        status_data   = [1]

    # ── Active assignments ─────────────────────────────────
    assignments = WorkerAssignment.objects.filter(
        is_active=True
    ).select_related('worker__user', 'production_line', 'task')

    return render(request, 'dashboard.html', {
        'stats': {
            'active_orders':  active_orders,
            'total_orders':   total_orders,
            'active_workers': active_workers,
            'units_today':    int(units_today),
            'defect_rate':    defect_rate,
        },
        'assignments':    assignments,
        'chart_hours':    json.dumps(chart_hours),
        'chart_units':    json.dumps(chart_units),
        'status_labels':  json.dumps(status_labels),
        'status_data':    json.dumps(status_data),
    })
