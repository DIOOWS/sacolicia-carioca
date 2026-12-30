from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django import forms
from django.core.paginator import Paginator
from decimal import Decimal
import json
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
        rows.append({"product": product, "quantity": quantity, "subtotal": subtotal, "valid": 1 <= quantity <= 9999})
        total += subtotal
    if len(rows) != len(data):
        request.session["cart"] = {str(row["product"].pk): row["quantity"] for row in rows}
        messages.warning(request, "Produtos indisponíveis foram removidos do carrinho.")
    token = request.session.setdefault("checkout_token", str(uuid4()))
    establishments, selected = selected_establishment_for(request, customer)
    return render(request, "commerce/cart.html", {"rows": rows, "total": total, "checkout_token": token, "establishments": establishments, "selected_establishment": selected})

def is_ajax(request):
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def cart_response(request, data, key, error=""):
    # Prices, quantities and checkout authorization are always server-derived.
    total = Decimal("0")
    valid = True
    items = {}
    if request.POST.get("source") == "cart":
        for p in Product.objects.filter(pk__in=data.keys(), active=True):
            quantity = data[str(p.pk)]
            subtotal = p.price * quantity
            items[str(p.pk)] = {"quantity": quantity,
                               "subtotal": str(subtotal), "valid": 1 <= quantity <= 9999}
            total += subtotal
            valid = valid and 1 <= quantity <= 9999
        valid = valid and len(items) == len(data)
    return JsonResponse({
        "ok": not error, "error": error, "product_id": key,
        "quantity": data.get(key, 0),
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
        elif quantity > 9999:
            error = "Limite de 9.999 unidades por produto no pedido."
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
        return cart_response(request, data, key, error)
    if error:
        messages.error(request, error)
    elif action == "add":
        messages.success(request, "Produto adicionado ao carrinho.")
    if request.POST.get("source") == "catalog" or (not request.POST.get("source") and action == "add"):
        params = {key: request.POST.get(key, "")[:100] for key in ("q", "categoria", "page") if request.POST.get(key)}
        return redirect(reverse("catalog") + ("?" + urlencode(params) if params else ""))
    return redirect("cart")

@login_required
@require_POST
def cart_batch(request):
    """Persist a group of absolute quantities in a single session write."""
    customer_for(request)
    cart = dict(cart_data(request))
    def result(data, error="", prices=None):
        # Include the authoritative snapshot so the client can reconcile rapid taps.
        if prices is None:
            prices = dict(Product.objects.filter(pk__in=data.keys(), active=True).values_list("pk", "price"))
        items = {}
        total = Decimal("0")
        for key, quantity in data.items():
            price = prices.get(int(key))
            if price is not None:
                subtotal = price * quantity
                items[key] = {"quantity": quantity, "subtotal": str(subtotal), "valid": 1 <= quantity <= 9999}
                total += subtotal
        return JsonResponse({
            "ok": not error, "error": error, "quantities": data,
            "count": len(data), "items": items, "total": str(total),
            "valid": len(items) == len(data) and all(item["valid"] for item in items.values()),
            "checkout_token": request.session.get("checkout_token", ""),
        }, status=400 if error else 200)

    try:
        payload = json.loads(request.body)
        changes = payload.get("changes") if isinstance(payload, dict) else None
        if not isinstance(changes, dict) or not 1 <= len(changes) <= 100:
            raise ValueError
        for key, quantity in changes.items():
            if (not key.isascii() or not key.isdigit() or len(key) > 19 or
                    not 1 <= int(key) <= 9223372036854775807 or str(int(key)) != key or
                    type(quantity) is not int or not 0 <= quantity <= 9999):
                raise ValueError
    except (ValueError, TypeError, UnicodeDecodeError):
        return result(cart, "Quantidades inválidas. Confira o carrinho.")

    updated = dict(cart)
    for key, quantity in changes.items():
        if quantity == 0:
            updated.pop(key, None)
        else:
            updated[key] = quantity
    if len(updated) > 100:
        return result(cart, "Limite de 100 produtos diferentes no carrinho.")

    # One product lookup for availability and authoritative prices.
    required = {int(key) for key, quantity in changes.items() if quantity}
    prices = dict(Product.objects.filter(pk__in=updated.keys(), active=True).values_list("pk", "price"))
    if not required.issubset(prices):
        return result(cart, "Um dos produtos não está mais disponível. Confira o carrinho.")

    if updated != cart:
        request.session["cart"] = updated
        request.session.pop("checkout_token", None)
    if payload.get("source") == "cart" and updated:
        request.session.setdefault("checkout_token", str(uuid4()))
    return result(updated, prices=prices)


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

