from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect
from django.urls import reverse
from .models import Customer


def is_customer(user):
    return user.is_authenticated and not user.is_staff and Customer.objects.filter(user=user, active=True).exists()


def is_manager(user):
    return user.is_authenticated and user.is_staff and user.is_active


class CustomerAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not is_customer(user):
            raise ValidationError("Usuário ou senha inválidos para a área do cliente.", code="invalid_login")

    error_messages = {**AuthenticationForm.error_messages,
                      "invalid_login": "Usuário ou senha inválidos para a área do cliente."}


class ManagementAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not is_manager(user):
            raise ValidationError("Usuário ou senha inválidos para a gestão.", code="invalid_login")

    error_messages = {**AuthenticationForm.error_messages,
                      "invalid_login": "Usuário ou senha inválidos para a gestão."}


class PortalLoginView(LoginView):
    template_name = "registration/login.html"
    management = False
    redirect_authenticated_user = False

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if self.management and is_manager(request.user):
                return redirect(self.get_success_url())
            if not self.management and is_customer(request.user):
                return redirect("catalog")
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_form_class(self):
        return ManagementAuthenticationForm if self.management else CustomerAuthenticationForm

    def get_success_url(self):
        # Do not redirect a portal login to a different portal via ?next=.
        if self.management:
            return reverse("management" if self.request.user.has_perm("commerce.change_order") else "admin:index")
        return reverse("catalog")

    def get_context_data(self, **kwargs):
        return super().get_context_data(portal_management=self.management, **kwargs)


class PortalLogoutView(LogoutView):
    def get_success_url(self):
        return reverse(self.portal_redirect)

    def dispatch(self, request, *args, **kwargs):
        self.portal_redirect = "management_login" if request.user.is_staff else "customer_login"
        return super().dispatch(request, *args, **kwargs)


class AdminPortalMiddleware:
    """A customer cannot enter the admin site, even by typing its URL."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith("/admin/") and request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied
        return self.get_response(request)
