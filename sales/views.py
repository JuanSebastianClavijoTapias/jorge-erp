from django.shortcuts import render
from django.contrib.auth.decorators import login_required


@login_required
def list(request):
    stats = {
        'monthly_sales': 0,
        'sales_growth': 0,
        'active_orders': 0,
        'pending_invoices': 0,
        'active_customers': 0,
    }
    return render(request, 'sales/list.html', {
        'stats': stats,
        'sales_orders': [],
    })
