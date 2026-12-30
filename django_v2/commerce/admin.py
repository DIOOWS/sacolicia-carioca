import logging
import os

import cloudinary
import cloudinary.uploader
from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.urls import reverse_lazy
from django.utils.html import format_html
from .models import Customer, Establishment, Product, Order, Category

logger = logging.getLogger(__name__)

admin.site.site_header = "Sacolícia · Gestão"
admin.site.site_title = "Administração Sacolícia"
admin.site.index_title = "Cadastros e administração"
admin.site.site_url = reverse_lazy("management")


class ProductAdminForm(forms.ModelForm):
    image_upload = forms.ImageField(
        label="Foto do produto",
        required=False,
        help_text="Envie uma foto JPG, PNG ou WebP de até 5 MB. A foto ficará disponível na vitrine.",
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )

    class Meta:
        model = Product
        fields = "__all__"
        help_texts = {"image_url": "Preenchida automaticamente ao enviar uma foto. Também aceita um endereço HTTPS."}

    def clean_image_upload(self):
        photo = self.cleaned_data.get("image_upload")
        if photo:
            if photo.size > 5 * 1024 * 1024:
                raise ValidationError("A foto precisa ter até 5 MB.")
            if photo.image.format not in ("JPEG", "PNG", "WEBP"):
                raise ValidationError("Use uma imagem JPG, PNG ou WebP.")
        return photo

    def _post_clean(self):
        super()._post_clean()
        photo = self.cleaned_data.get("image_upload")
        if not photo or self.errors:
            return
        env = {key: os.getenv("CLOUDINARY_" + key.upper()) for key in ("cloud_name", "api_key", "api_secret")}
        if not all(env.values()):
            self.add_error("image_upload", "O armazenamento de imagens ainda não está configurado.")
            return
        try:
            photo.seek(0)
            result = cloudinary.uploader.upload(
                photo, **env, secure=True, resource_type="image",
                folder="sacolicia/produtos", overwrite=False,
                unique_filename=True, timeout=20,
                transformation=[{"width": 1200, "height": 1200, "crop": "limit"}],
            )
            url = result["secure_url"]
            URLValidator(schemes=["https"])(url)
            if len(url) > 500:
                raise ValueError("Image address too long")
        except Exception:
            logger.warning("Falha no armazenamento da imagem do produto.")
            self.add_error("image_upload", "Não foi possível enviar a foto. Tente novamente.")
            return
        self.instance.image_url = url
        self.cleaned_data["image_url"] = url


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "active")
    search_fields = ("name", "user__username")
    list_select_related = ("user",)


@admin.register(Establishment)
class EstablishmentAdmin(admin.ModelAdmin):
    list_display = ("name", "customer", "active")
    search_fields = ("name", "customer__name")
    list_select_related = ("customer",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    list_display = ("photo_preview", "name", "sku", "category", "price", "active")
    list_select_related = ("category",)
    search_fields = ("name", "sku")
    list_filter = ("active", "category")
    readonly_fields = ("photo_preview", "sku")
    fieldsets = (
        ("Dados do produto", {"fields": ("name", "category", "price", "active", "sku")}),
        ("Imagem da vitrine", {"fields": ("photo_preview", "image_upload", "image_url")}),
    )

    @admin.display(description="Foto")
    def photo_preview(self, obj):
        if obj and obj.image_url:
            return format_html('<img src="{}" alt="Foto do produto" width="80" height="80" style="object-fit:cover;border-radius:8px">', obj.image_url)
        return "Sem foto"


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "establishment", "status", "total", "created_at")
    list_filter = ("status",)
    list_select_related = ("establishment",)
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
