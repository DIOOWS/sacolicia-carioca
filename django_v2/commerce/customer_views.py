from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django import forms
from django.core.paginator import Paginator
from decimal import Decimal
from uuid import uuid4
from urllib.parse import urlencode
from django.urls import reverse
from django.contrib import messages
from django.http import JsonResponse
from .models import Customer, Establishment, Product

def customer_for(request):
    if request.user.is_staff:
        raise PermissionDenied
    customer = Customer.objects.filter(user=request.user, active=True).first()
    if customer is None:
        raise PermissionDenied
    return customer

def selected_establishment_for(request, customer):
    establishments = list(customer.establishments.filter(active=True).order_by("name", "pk"))
    selected = request.session.get("selected_establishment")
    ids = {e.pk for e in establishments}
    if selected not in ids:
        selected = establishments[0].pk if establishments else None
    return establishments, selected

@login_required
@require_POST
def select_establishment(request):
    customer = customer_for(request)
    value = request.POST.get("establishment", "")
    establishment = get_object_or_404(Establishment, pk=int(value) if value.isdigit() and len(value) < 18 else None, customer=customer, active=True)
    request.session["selected_establishment"] = establishment.pk
    if is_ajax(request):
        return JsonResponse({"ok": True, "selected": establishment.pk})
    return redirect("catalog")

def cart_data(request):
    return request.session.get("cart", {})

@login_required
def cart(request):
    customer = customer_for(request)
    data = cart_data(request)
    products = Product.objects.filter(pk__in=data.keys(), active=True)
    rows = []
    total = Decimal("0")
    for product in products:
        quantity = data[str(product.pk)]
        subtotal = product.price * quantity
        rows.append({"product": product, "quantity": quantity, "subtotal": subtotal, "valid": quantity <= product.stock})
        total += subtotal
    if len(rows) != len(data):
        request.session["cart"] = {str(row["product"].pk): row["quantity"] for row in rows}
        messages.warning(request, "Produtos indisponíveis foram removidos do carrinho.")
    token = request.session.setdefault("checkout_token", str(uuid4()))
    establishments, selected = selected_establishment_for(request, customer)
    return render(request, "commerce/cart.html", {"rows": rows, "total": total, "checkout_token": token, "establishments": establishments, "selected_establishment": selected})

def is_ajax(request):
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def cart_response(request, data, key, product, error=""):
    # Prices, item stock and checkout authorization are always server-derived.
    total = Decimal("0")
    valid = True
    items = {}
    if request.POST.get("source") == "cart":
        for p in Product.objects.filter(pk__in=data.keys(), active=True):
            quantity = data[str(p.pk)]
            subtotal = p.price * quantity
            items[str(p.pk)] = {"quantity": quantity, "stock": p.stock,
                               "subtotal": str(subtotal), "valid": quantity <= p.stock}
            total += subtotal
            valid = valid and quantity <= p.stock
        valid = valid and len(items) == len(data)
    return JsonResponse({
        "ok": not error, "error": error, "product_id": key,
        "quantity": data.get(key, 0), "stock": product.stock if product else 0,
        "count": len(data), "total": str(total), "valid": valid,
        "items": items, "checkout_token": request.session.get("checkout_token", ""),
    }, status=400 if error else 200)


@login_required
@require_POST
def cart_update(request, pk):
    customer_for(request)
    data = dict(cart_data(request))
    key = str(pk)
    action = request.POST.get("action")
    current = data.get(key, 0)
    product = Product.objects.filter(pk=pk, active=True).first()
    error = ""
    if action == "remove":
        quantity = 0
    elif action in ("add", "decrease", "update", "set"):
        try:
            amount = int(request.POST.get("quantity", "1"))
        except (ValueError, TypeError):
            amount = -1
        if amount < 0:
            quantity, error = current, "Quantidade inválida."
        elif action == "add":
            quantity = current + amount
        elif action == "decrease":
            quantity = max(0, current - amount)
        else:
            quantity = amount
    else:
        quantity, error = current, "Ação inválida."
    if not error:
        if quantity == 0:
            data.pop(key, None)
        elif not product:
            error = "Produto indisponível."
        elif quantity > 9999 or (quantity > product.stock and quantity >= current):
            error = "Quantidade indisponível em estoque."
        elif key not in data and len(data) >= 100:
            error = "Limite de 100 produtos diferentes no carrinho."
        else:
            data[key] = quantity
    if not error and data != cart_data(request):
        request.session["cart"] = data
        request.session.pop("checkout_token", None)
    if is_ajax(request):
        if request.POST.get("source") == "cart" and data:
            request.session.setdefault("checkout_token", str(uuid4()))
        return cart_response(request, data, key, product, error)
    if error:
        messages.error(request, error)
    elif action == "add":
        messages.success(request, "Produto adicionado ao carrinho.")
    if request.POST.get("source") == "catalog" or (not request.POST.get("source") and action == "add"):
        params = {key: request.POST.get(key, "")[:100] for key in ("q", "categoria", "page") if request.POST.get(key)}
        return redirect(reverse("catalog") + ("?" + urlencode(params) if params else ""))
    return redirect("cart")

class EstablishmentForm(forms.ModelForm):
    class Meta:
        model = Establishment
        fields = ("name", "address")
        labels = {"name": "Nome do estabelecimento", "address": "Endereço completo"}

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ("name",)
        labels = {"name": "Nome"}

@login_required
def profile(request):
    customer = customer_for(request)
    form = ProfileForm(request.POST or None, instance=customer)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("profile")
    page = Paginator(customer.establishments.filter(active=True).order_by("name", "pk"), 15).get_page(request.GET.get("page"))
    return render(request, "commerce/profile.html", {"form": form, "page_obj": page})

@login_required
def establishment_edit(request, pk=None):
    customer = customer_for(request)
    instance = get_object_or_404(Establishment, pk=pk, customer=customer, active=True) if pk is not None else Establishment(customer=customer)
    form = EstablishmentForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("profile")
    return render(request, "commerce/establishment_form.html", {"form": form, "editing": pk is not None})

