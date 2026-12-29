from django.contrib import admin
from .models import Customer, Establishment, Product, Order, OrderItem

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

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "price", "stock", "active")
    search_fields = ("name", "sku")
    list_filter = ("active",)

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
