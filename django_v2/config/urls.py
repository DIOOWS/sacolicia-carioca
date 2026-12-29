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

from django.contrib.auth.views import LogoutView
from commerce.views import catalog
from commerce import customer_views, order_views

urlpatterns = [
    path("", catalog, name="catalog"),
    path("cart/", customer_views.cart, name="cart"),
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
    path("admin/", admin.site.urls),
    path("accounts/logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("healthz/", health),
]

