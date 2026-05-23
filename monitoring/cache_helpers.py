import time
from django.core.cache import cache
from django.db.models import Sum
from users.models import WorkerProfile
from monitoring.models import WorkerPerformanceLog

# TTL constants
CACHE_TTL_SHORT = 5       # 5 segundos para contadores en vivo
CACHE_TTL_MEDIUM = 300    # 5 minutos para estadísticas generales
CACHE_TTL_LONG = 3600     # 1 hora para resúmenes históricos

def get_or_set_live_dashboard_stats():
    """
    Retorna las métricas globales del dashboard.
    Si no están en caché, las calcula desde la base de datos y las guarda
    por 5 segundos para no sobrecargar PostgreSQL con múltiples supervisores.
    """
    cache_key = "monitoring:dashboard_live_stats"
    stats = cache.get(cache_key)
    if stats is not None:
        return stats

    from django.utils import timezone
    from datetime import timedelta
    now = timezone.now()
    one_hour_ago = now - timedelta(hours=1)

    active_workers_count = WorkerPerformanceLog.objects.filter(
        timestamp__gte=one_hour_ago
    ).values('worker').distinct().count()

    hour_stats = WorkerPerformanceLog.objects.filter(
        timestamp__gte=one_hour_ago
    ).aggregate(
        total_produced=Sum('quantity_produced'),
        total_defects=Sum('defective_quantity')
    )

    total_produced = hour_stats['total_produced'] or 0
    total_defects = hour_stats['total_defects'] or 0
    defect_rate = (total_defects / total_produced * 100) if total_produced > 0 else 0.00

    stats = {
        "active_workers": active_workers_count,
        "hourly_throughput": float(total_produced),
        "defect_rate": float(defect_rate),
        "timestamp": time.time()
    }

    cache.set(cache_key, stats, CACHE_TTL_SHORT)
    return stats


def update_worker_live_counter(worker_id, increment_produced, increment_defects):
    """
    Actualiza los contadores de producción del turno actual para un operario.
    Usa el caché en memoria de Django (sin Redis).
    """
    produced_key = f"worker:{worker_id}:live_produced"
    defects_key = f"worker:{worker_id}:live_defects"

    current_produced = cache.get(produced_key, 0)
    cache.set(produced_key, current_produced + int(increment_produced), CACHE_TTL_MEDIUM)

    if increment_defects > 0:
        current_defects = cache.get(defects_key, 0)
        cache.set(defects_key, current_defects + int(increment_defects), CACHE_TTL_MEDIUM)


def get_worker_live_counters(worker_id):
    """
    Retorna los contadores en caché de un operario para el turno actual.
    """
    return {
        "live_produced": cache.get(f"worker:{worker_id}:live_produced", 0),
        "live_defects": cache.get(f"worker:{worker_id}:live_defects", 0),
    }


def get_worker_hourly_metrics(worker_id):
    """
    Reads cached production numbers for a specific worker.
    """
    produced_key = f"worker:{worker_id}:live_produced"
    defects_key = f"worker:{worker_id}:live_defects"
    
    produced = cache.get(produced_key, 0)
    defects = cache.get(defects_key, 0)
    
    return {
        "worker_id": worker_id,
        "produced": produced,
        "defects": defects,
        "defect_rate": (defects / produced * 100) if produced > 0 else 0.0
    }
