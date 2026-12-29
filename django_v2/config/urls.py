from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse
from django.contrib.auth.views import LogoutView
from commerce.views import catalog
from commerce import customer_views

urlpatterns = [
    path("", catalog, name="catalog"),
    path("cart/", customer_views.cart, name="cart"),
    path("cart/<int:pk>/", customer_views.cart_update, name="cart_update"),
    path("profile/", customer_views.profile, name="profile"),
    path("profile/establishments/new/", customer_views.establishment_edit, name="establishment_new"),
    path("profile/establishments/<int:pk>/", customer_views.establishment_edit, name="establishment_edit"),
    path("admin/", admin.site.urls),
    path("accounts/logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("healthz/", lambda request: HttpResponse("ok")),
]
