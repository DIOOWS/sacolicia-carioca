from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render, redirect
from .models import Customer, Product
from .customer_views import selected_establishment_for, cart_data

@login_required
def catalog(request):
    if request.user.is_staff:
        return redirect("management" if request.user.has_perm("commerce.change_order") else "admin:index")
    customer = Customer.objects.filter(user=request.user, active=True).first()
    if not customer:
        raise PermissionDenied
    query = request.GET.get("q", "").strip()[:100]
    products = Product.objects.filter(active=True, stock__gt=0).order_by("name", "pk")
    if query:
        products = products.filter(name__icontains=query)
    category = request.GET.get("categoria", "")
    if category in Product.Category.values:
        products = products.filter(category=category)
    else:
        category = ""
    establishments, selected = selected_establishment_for(request, customer)
    page = Paginator(products, 24).get_page(request.GET.get("page"))
    quantities = cart_data(request)
    for product in page:
        product.cart_quantity = quantities.get(str(product.pk), 0)
    return render(request, "commerce/catalog.html", {"page_obj": page, "query": query, "category": category, "establishments": establishments, "selected_establishment": selected})

