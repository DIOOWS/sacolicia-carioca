from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from uuid import uuid4
from urllib.parse import urlsplit, urlunsplit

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

def generate_sku():
    return "SC-" + uuid4().hex.upper()


def generate_category_code():
    return uuid4().hex


class Category(models.Model):
    code = models.CharField(max_length=32, primary_key=True, default=generate_category_code, editable=False)
    name = models.CharField("Nome", max_length=80, unique=True)

    class Meta:
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, null=True, blank=True, verbose_name="Categoria")
    name = models.CharField("Nome", max_length=180)
    sku = models.CharField("Código do produto (SKU)", max_length=60, unique=True, default=generate_sku, editable=False)
    price = models.DecimalField("Preço unitário", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    # Mantido apenas para preservar os dados antigos; controle de estoque suspenso.
    stock = models.PositiveIntegerField("Estoque disponível", default=0, editable=False)
    image_url = models.URLField("URL da imagem", blank=True, max_length=500)
    active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"

    @property
    def thumbnail_url(self):
        """Use a smaller delivery variant without changing the stored original."""
        if not self.image_url:
            return ""
        try:
            url = urlsplit(self.image_url)
            if (url.scheme == "https" and url.netloc == "res.cloudinary.com" and
                    "/image/upload/" in url.path and not url.query and not url.fragment and
                    "/s--" not in url.path):
                path = url.path.replace("/image/upload/", "/image/upload/f_auto,q_auto,c_limit,w_560/", 1)
                return urlunsplit(url._replace(path=path))
        except ValueError:
            pass
        return self.image_url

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

