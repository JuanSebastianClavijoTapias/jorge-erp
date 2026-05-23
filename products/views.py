from django.shortcuts import render
from .models import Product, InventoryStock


def products_list(request):
    products = Product.objects.select_related('stock').order_by('product_type', 'name')

    counts = {
        'total':        Product.objects.count(),
        'raw':          Product.objects.filter(product_type='RAW').count(),
        'intermediate': Product.objects.filter(product_type='INT').count(),
        'finished':     Product.objects.filter(product_type='FIN').count(),
    }

    return render(request, 'products/list.html', {
        'products': products,
        'counts':   counts,
    })
