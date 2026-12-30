from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from uuid import uuid4

class Customer(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, verbose_name="Usuário")
    name = models.CharField("Nome", max_length=180)
    active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"

    def __str__(self):
        return self.name

class Establishment(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="establishments", verbose_name="Cliente")
    name = models.CharField("Nome", max_length=180)
    address = models.CharField("Endereço", max_length=300)
    active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Estabelecimento"
        verbose_name_plural = "Estabelecimentos"

    def __str__(self):
        return self.name

class Product(models.Model):
    class Category(models.TextChoices):
        FRUIT = "fruit", "Frutas"
        CREAMY = "creamy", "Cremosos"

    category = models.CharField("Categoria", max_length=12, choices=Category.choices, blank=True, default="")
    name = models.CharField("Nome", max_length=180)
    sku = models.CharField("Código do produto (SKU)", max_length=60, unique=True)
    price = models.DecimalField("Preço unitário", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    stock = models.PositiveIntegerField("Estoque disponível", default=0)
    image_url = models.URLField("URL da imagem", blank=True, max_length=500)
    active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"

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
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, verbose_name="Cliente")
    checkout_token = models.UUIDField("Identificador do pedido", default=uuid4, unique=True, editable=False)
    delivery_name = models.CharField("Estabelecimento de entrega", max_length=180)
    delivery_address = models.CharField("Endereço de entrega", max_length=300)
    establishment = models.ForeignKey(Establishment, on_delete=models.PROTECT, verbose_name="Estabelecimento")
    status = models.CharField("Situação", max_length=20, choices=Status.choices, default=Status.REVIEW, db_index=True)
    created_at = models.DateTimeField("Data do pedido", auto_now_add=True, db_index=True)
    paid_at = models.DateTimeField("Pagamento confirmado em", null=True, blank=True)
    total = models.DecimalField("Total", max_digits=12, decimal_places=2, default=0)
    pix_url = models.URLField("Link Pix", blank=True, max_length=500)
    class Meta:
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items", verbose_name="Pedido")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name="Produto")
    quantity = models.PositiveIntegerField("Quantidade", validators=[MinValueValidator(1)])
    unit_price = models.DecimalField("Preço unitário", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    class Meta:
        verbose_name = "Item do pedido"
        verbose_name_plural = "Itens do pedido"
        constraints = [models.UniqueConstraint(fields=["order", "product"], name="unique_order_product"), models.CheckConstraint(condition=models.Q(quantity__gt=0), name="positive_order_quantity")]

