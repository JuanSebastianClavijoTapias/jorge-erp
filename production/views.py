from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import ProductionOrder


@login_required
def orders_list(request):
    orders = ProductionOrder.objects.select_related(
        'product', 'production_line'
    ).order_by('-created_at')

    counts = {
        'planned':  ProductionOrder.objects.filter(status='PLANNED').count(),
        'running':  ProductionOrder.objects.filter(status='RUNNING').count(),
        'on_hold':  ProductionOrder.objects.filter(status='HOLD').count(),
        'finished': ProductionOrder.objects.filter(status='FINISHED').count(),
    }

    return render(request, 'production/orders_list.html', {
        'orders': orders,
        'counts': counts,
    })
