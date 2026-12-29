from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse
from django.contrib.auth.views import LogoutView
from commerce.views import catalog

urlpatterns = [
    path("", catalog, name="catalog"),
    path("admin/", admin.site.urls),
    path("accounts/logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("healthz/", lambda request: HttpResponse("ok")),
]
