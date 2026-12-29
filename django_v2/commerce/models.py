from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from uuid import uuid4

class Customer(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.CharField(max_length=180)
    active = models.BooleanField(default=True)
    def __str__(self):
        return self.name

class Establishment(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="establishments")
    name = models.CharField(max_length=180)
    address = models.CharField(max_length=300)
    active = models.BooleanField(default=True)
    def __str__(self):
        return self.name

class Product(models.Model):
    name = models.CharField(max_length=180)
    sku = models.CharField(max_length=60, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    stock = models.PositiveIntegerField(default=0)
    image_url = models.URLField(blank=True, max_length=500)
    active = models.BooleanField(default=True)
    def __str__(self):
        return self.name

class Order(models.Model):
    class Status(models.TextChoices):
        REVIEW = "review", "Aguardando verificação"
        PAYMENT = "payment", "Aguardando pagamento"
        ANALYSIS = "analysis", "Pagamento em análise"
        PAID = "paid", "Pagamento confirmado"
        COMPLETE = "complete", "Concluído"
        CANCELLED = "cancelled", "Cancelado"
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    checkout_token = models.UUIDField(default=uuid4, unique=True, editable=False)
    delivery_name = models.CharField(max_length=180)
    delivery_address = models.CharField(max_length=300)
    establishment = models.ForeignKey(Establishment, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REVIEW, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pix_url = models.URLField(blank=True, max_length=500)

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "product"], name="unique_order_product"), models.CheckConstraint(condition=models.Q(quantity__gt=0), name="positive_order_quantity")]

