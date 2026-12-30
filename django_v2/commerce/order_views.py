from decimal import Decimal
from uuid import uuid4
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.paginator import Paginator
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .customer_views import customer_for, cart_data
from .models import Establishment, Order, OrderItem, Product, Customer

@login_required
@require_POST
def checkout(request):
    customer = customer_for(request)
    data = cart_data(request)
    token = request.POST.get("checkout_token")
    if not token or token != request.session.get("checkout_token"):
        messages.error(request, "Revise o carrinho antes de enviar.")
        return redirect("cart")
    establishment = get_object_or_404(Establishment, pk=request.POST.get("establishment") if request.POST.get("establishment","").isdigit() else None, customer=customer, active=True)
    products = list(Product.objects.filter(pk__in=data.keys(), active=True))
    if not data or len(products) != len(data) or any(not 1 <= data[str(p.pk)] <= p.stock for p in products):
        messages.error(request, "Revise os produtos e as quantidades disponíveis.")
        return redirect("cart")
    total = sum((p.price * data[str(p.pk)] for p in products), Decimal("0"))
    if total > Decimal("9999999999.99"):
        messages.error(request, "Valor acima do limite do pedido.")
        return redirect("cart")
    with transaction.atomic():
        order, created = Order.objects.get_or_create(checkout_token=token, defaults={"customer": customer, "establishment": establishment, "total": total, "delivery_name": establishment.name, "delivery_address": establishment.address})
        if order.customer_id != customer.pk:
            raise PermissionDenied
        if created:
            OrderItem.objects.bulk_create([OrderItem(order=order, product=p, quantity=data[str(p.pk)], unit_price=p.price) for p in products])
    request.session.pop("cart", None)
    request.session.pop("checkout_token", None)
    return redirect("order_detail", pk=order.pk)

@login_required
def orders(request):
    customer = customer_for(request)
    page = Paginator(Order.objects.filter(customer=customer).order_by("-created_at", "-pk"), 15).get_page(request.GET.get("page"))
    return render(request, "commerce/orders.html", {"page_obj": page})

@login_required
def order_detail(request, pk):
    customer = customer_for(request)
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), pk=pk, customer=customer)
    return render(request, "commerce/order_detail.html", {"order": order})

@login_required
@require_POST
def notify_payment(request, pk):
    customer = customer_for(request)
    changed = Order.objects.filter(pk=pk, customer=customer, status=Order.Status.PAYMENT).exclude(pix_url="").update(status=Order.Status.ANALYSIS)
    if not changed:
        messages.error(request, "Pedido não disponível para informar pagamento.")
    return redirect("order_detail", pk=pk)

def manager_required(view):
    from functools import wraps
    @wraps(view)
    @login_required(login_url="management_login")
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff or not request.user.has_perm("commerce.change_order"):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped

@manager_required
def management(request):
    status = request.GET.get("status", "")
    qs = Order.objects.select_related("customer").order_by("-created_at", "-pk")
    page = Paginator(qs.filter(status=status) if status in Order.Status.values else qs, 15).get_page(request.GET.get("page"))
    stats = {"review": qs.filter(status=Order.Status.REVIEW).count(), "payment": qs.filter(status__in=[Order.Status.PAYMENT, Order.Status.ANALYSIS]).count(), "clients": Customer.objects.filter(active=True).count(), "stock": Product.objects.filter(active=True).aggregate(n=Sum("stock"))["n"] or 0}
    return render(request, "commerce/management.html", {"page_obj": page, "stats": stats, "statuses": Order.Status.choices, "selected": status})

@manager_required
def manage_order(request, pk):
    order = get_object_or_404(Order.objects.select_related("customer").prefetch_related("items__product"), pk=pk)
    return render(request, "commerce/order_detail.html", {"order": order, "management": True})

@transaction.atomic
def transition(pk, action, pix_url=""):
    order = Order.objects.select_for_update().get(pk=pk)
    S = Order.Status
    if action == "approve" and order.status == S.REVIEW:
        if not pix_url or len(pix_url)>500:
            raise ValidationError("Informe o link Pix deste pedido.")
        URLValidator(schemes=["https"])(pix_url)
        items = list(order.items.order_by("product_id"))
        if not items:
            raise ValidationError("Pedido vazio.")
        for item in items:
            if not Product.objects.filter(pk=item.product_id, active=True, stock__gte=item.quantity).update(stock=F("stock")-item.quantity):
                raise ValidationError("Estoque insuficiente. Nenhuma baixa foi efetuada.")
        order.status, order.pix_url = S.PAYMENT, pix_url
    elif action == "confirm" and order.status in (S.PAYMENT, S.ANALYSIS):
        order.status, order.paid_at = S.PAID, timezone.now()
    elif action == "complete" and order.status == S.PAID:
        order.status = S.COMPLETE
    elif action == "cancel" and order.status in (S.REVIEW, S.PAYMENT):
        if order.status == S.PAYMENT:
            for item in order.items.order_by("product_id"):
                Product.objects.filter(pk=item.product_id).update(stock=F("stock")+item.quantity)
        order.status = S.CANCELLED
    elif action == "reject_payment" and order.status == S.ANALYSIS:
        order.status = S.PAYMENT
    else:
        raise ValidationError("Esta operação não é permitida na etapa atual.")
    order.save(update_fields=["status", "pix_url", "paid_at"])

@manager_required
@require_POST
def manage_action(request, pk):
    get_object_or_404(Order, pk=pk)
    try:
        transition(pk, request.POST.get("action"), request.POST.get("pix_url", "").strip())
        messages.success(request, "Pedido atualizado.")
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    return redirect("manage_order", pk=pk)
