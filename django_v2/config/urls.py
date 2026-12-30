from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse
from django.db import connection, DatabaseError

def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return HttpResponse("ok")
    except DatabaseError:
        return HttpResponse("database unavailable", status=503)

from django.views.generic import RedirectView
from commerce.auth_views import PortalLoginView, PortalLogoutView
from commerce.views import catalog
from commerce import customer_views, order_views, pwa

urlpatterns = [
    path("manifest.webmanifest", pwa.manifest, name="pwa_manifest"),
    path("sw.js", pwa.service_worker, name="pwa_worker"),
    path("", catalog, name="catalog"),
    path("cliente/estabelecimento/", customer_views.select_establishment, name="select_establishment"),
    path("cart/", customer_views.cart, name="cart"),
    path("cart/batch/", customer_views.cart_batch, name="cart_batch"),
    path("cart/<int:pk>/", customer_views.cart_update, name="cart_update"),
    path("profile/", customer_views.profile, name="profile"),
    path("profile/establishments/new/", customer_views.establishment_edit, name="establishment_new"),
    path("profile/establishments/<int:pk>/", customer_views.establishment_edit, name="establishment_edit"),
    path("checkout/", order_views.checkout, name="checkout"),
    path("orders/", order_views.orders, name="orders"),
    path("orders/<int:pk>/", order_views.order_detail, name="order_detail"),
    path("orders/<int:pk>/paid/", order_views.notify_payment, name="notify_payment"),
    path("gestao/", order_views.management, name="management"),
    path("gestao/pedidos/<int:pk>/", order_views.manage_order, name="manage_order"),
    path("gestao/pedidos/<int:pk>/action/", order_views.manage_action, name="manage_action"),
    path("cliente/entrar/", PortalLoginView.as_view(), name="customer_login"),
    path("gestao/entrar/", PortalLoginView.as_view(management=True), name="management_login"),
    path("admin/login/", RedirectView.as_view(pattern_name="management_login", query_string=True)),
    path("admin/", admin.site.urls),
    path("accounts/login/", RedirectView.as_view(pattern_name="customer_login", query_string=True), name="login"),
    path("accounts/logout/", PortalLogoutView.as_view(), name="logout"),
    path("healthz/", health),
]

