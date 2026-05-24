from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from products.models import InventoryStock


@login_required
def overview(request):
    stocks = InventoryStock.objects.select_related('product').all()

    total_value = sum(
        s.quantity_on_hand * (s.product.cost or 0) for s in stocks
    )
    low_stock_items = [
        s for s in stocks if 0 < s.quantity_available <= s.safety_stock
    ]
    zero_stock_items = [s for s in stocks if s.quantity_available <= 0]
    total_reserved = sum(s.quantity_reserved for s in stocks)

    stats = {
        'total_value': total_value,
        'total_items': stocks.count(),
        'low_stock': len(low_stock_items),
        'zero_stock': len(zero_stock_items),
        'total_reserved': total_reserved,
    }

    return render(request, 'inventory/overview.html', {
        'stocks': stocks,
        'low_stock_items': low_stock_items,
        'stats': stats,
    })
