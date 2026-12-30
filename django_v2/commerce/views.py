from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render, redirect
from .models import Category, Customer, Product
from .customer_views import selected_establishment_for, cart_data

@login_required
def catalog(request):
    if request.user.is_staff:
        return redirect("management" if request.user.has_perm("commerce.change_order") else "admin:index")
    customer = Customer.objects.filter(user=request.user, active=True).first()
    if not customer:
        raise PermissionDenied
    query = request.GET.get("q", "").strip()[:100]
    products = Product.objects.filter(active=True).order_by("name", "pk")
    if query:
        products = products.filter(name__icontains=query)
    category = request.GET.get("categoria", "")
    categories = list(Category.objects.all())
    if category in {item.pk for item in categories}:
        products = products.filter(category_id=category)
    else:
        category = ""
    establishments, selected = selected_establishment_for(request, customer)
    page = Paginator(products, 24).get_page(request.GET.get("page"))
    quantities = cart_data(request)
    for product in page:
        product.cart_quantity = quantities.get(str(product.pk), 0)
    local_catalog = not query and not category and page.paginator.num_pages == 1
    return render(request, "commerce/catalog.html", {"local_catalog": local_catalog, "page_obj": page, "query": query, "category": category, "categories": categories, "establishments": establishments, "selected_establishment": selected})

