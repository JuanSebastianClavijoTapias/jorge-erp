import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Sum
from django.utils import timezone
from datetime import timedelta

from users.models import User
from monitoring.models import WorkerPerformanceLog


@login_required
def overview(request):
    workers = User.objects.select_related('worker_profile').all()
    active_workers = workers.filter(is_active=True).count()
    profile_agg = workers.filter(worker_profile__isnull=False).aggregate(
        avg_eff=Avg('worker_profile__average_efficiency'),
        avg_defect=Avg('worker_profile__average_defect_rate'),
    )
    stats = {
        'total_workers': workers.count(),
        'active_workers': active_workers,
        'avg_efficiency': profile_agg['avg_eff'] or 0,
        'avg_defect_rate': profile_agg['avg_defect'] or 0,
        'tasks_today': 0,
        'total_tasks_today': 0,
    }
    return render(request, 'hr/overview.html', {'workers': workers, 'stats': stats})


@login_required
def performance(request):
    now = timezone.now()
    period = request.GET.get('period', 'month')

    if period == 'today':
        since = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == 'week':
        since = now - timedelta(days=7)
    else:
        since = now - timedelta(days=30)

    workers = User.objects.select_related('worker_profile').filter(worker_profile__isnull=False)
    worker_data = []
    global_produced = 0
    global_defects = 0
    max_produced = 1

    for w in workers:
        logs = WorkerPerformanceLog.objects.filter(worker=w.worker_profile, timestamp__gte=since)
        agg = logs.aggregate(total=Sum('quantity_produced'), defects=Sum('defective_quantity'))
        total_produced = float(agg['total'] or 0)
        total_defects = float(agg['defects'] or 0)
        log_count = logs.count()
        defect_rate = round((total_defects / total_produced * 100), 2) if total_produced > 0 else 0.0
        avg_eff = float(w.worker_profile.average_efficiency or 0)
        fn = w.first_name or w.username
        ln = w.last_name or ''
        worker_data.append({
            'name': w.get_full_name() or w.username,
            'initials': (fn[:1] + ln[:1]).upper() or w.username[:2].upper(),
            'code': w.worker_profile.worker_code,
            'role': w.get_role_display() if hasattr(w, 'get_role_display') else w.role,
            'total_produced': total_produced,
            'total_defects': total_defects,
            'defect_rate': defect_rate,
            'avg_efficiency': avg_eff,
            'log_count': log_count,
        })
        global_produced += total_produced
        global_defects += total_defects
        if total_produced > max_produced:
            max_produced = total_produced

    worker_data.sort(key=lambda x: x['avg_efficiency'], reverse=True)

    from production.models import WorkerAssignment
    active_workers = WorkerAssignment.objects.filter(is_active=True).count()
    profile_agg = workers.aggregate(
        avg_eff=Avg('worker_profile__average_efficiency'),
    )
    global_defect_rate = round((global_defects / global_produced * 100), 2) if global_produced > 0 else 0.0

    stats = {
        'active_workers': active_workers,
        'total_workers': workers.count(),
        'avg_efficiency': profile_agg['avg_eff'] or 0,
        'total_produced': global_produced,
        'global_defect_rate': global_defect_rate,
        'max_produced': max_produced,
    }

    top = worker_data[:8]
    return render(request, 'hr/performance.html', {
        'stats': stats,
        'worker_data': worker_data,
        'chart_names': json.dumps([w['name'].split()[0] for w in top]),
        'chart_efficiency': json.dumps([round(w['avg_efficiency'], 1) for w in top]),
        'chart_produced': json.dumps([w['total_produced'] for w in top]),
        'chart_defects': json.dumps([w['defect_rate'] for w in top]),
    })
