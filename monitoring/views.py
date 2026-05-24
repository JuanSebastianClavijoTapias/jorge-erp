import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from datetime import timedelta
from django.db.models import Sum, Avg

from production.models import ProductionOrder, WorkerAssignment
from monitoring.models import WorkerPerformanceLog
from products.models import InventoryStock
from users.models import User


@login_required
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
        'inv_stats': _inventory_summary(),
    })


def _inventory_summary():
    stocks = InventoryStock.objects.select_related('product').all()
    total_value = sum(s.quantity_on_hand * (s.product.cost or 0) for s in stocks)
    low_stock = sum(1 for s in stocks if 0 < s.quantity_available <= s.safety_stock)
    zero_stock = sum(1 for s in stocks if s.quantity_available <= 0)
    total_reserved = sum(s.quantity_reserved for s in stocks)
    return {
        'total_value': total_value,
        'total_items': stocks.count(),
        'low_stock': low_stock,
        'zero_stock': zero_stock,
        'total_reserved': total_reserved,
    }


@login_required
def kpis_overview(request):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Producción
    active_orders = ProductionOrder.objects.filter(status='RUNNING').count()
    total_orders = ProductionOrder.objects.count()
    logs_today = WorkerPerformanceLog.objects.filter(
        timestamp__gte=today_start
    ).aggregate(total=Sum('quantity_produced'), defects=Sum('defective_quantity'))
    units_today = logs_today['total'] or 0
    defects_today = logs_today['defects'] or 0
    defect_rate = round((defects_today / units_today * 100), 1) if units_today > 0 else 0.0

    # Personal
    workers = User.objects.select_related('worker_profile').all()
    active_workers = WorkerAssignment.objects.filter(is_active=True).count()
    profile_agg = workers.filter(worker_profile__isnull=False).aggregate(
        avg_eff=Avg('worker_profile__average_efficiency'),
        avg_defect=Avg('worker_profile__average_defect_rate'),
    )
    tasks_today = WorkerPerformanceLog.objects.filter(timestamp__gte=today_start).count()

    # Bar chart últimas 8 horas
    chart_hours, chart_units = [], []
    for i in range(7, -1, -1):
        slot_start = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=i)
        slot_end = slot_start + timedelta(hours=1)
        count = WorkerPerformanceLog.objects.filter(
            timestamp__gte=slot_start, timestamp__lt=slot_end
        ).aggregate(total=Sum('quantity_produced'))['total'] or 0
        chart_hours.append(slot_start.strftime('%H:00'))
        chart_units.append(float(count))

    return render(request, 'monitoring/kpis.html', {
        'prod': {
            'active_orders': active_orders,
            'total_orders': total_orders,
            'units_today': int(units_today),
            'defect_rate': defect_rate,
            'oee': '—',
        },
        'hr': {
            'active_workers': active_workers,
            'total_workers': workers.count(),
            'avg_efficiency': profile_agg['avg_eff'] or 0,
            'avg_defect_rate': profile_agg['avg_defect'] or 0,
            'tasks_today': tasks_today,
        },
        'inv': _inventory_summary(),
        'chart_hours': json.dumps(chart_hours),
        'chart_units': json.dumps(chart_units),
    })
