from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from django.core.exceptions import ValidationError
from .models import Customer, Establishment, Product, Order
from .order_views import transition

class CommerceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("comprador", password="test-password")
        self.customer = Customer.objects.create(user=self.user, name="Cliente")
        self.est = Establishment.objects.create(customer=self.customer, name="Loja", address="Rua Teste")
        self.prod = Product.objects.create(name="Morango", sku="MOR", price="2.50", stock=5)
        self.client.force_login(self.user)
    def buy(self):
        self.client.post(reverse("cart_update", args=[self.prod.pk]), {"action":"add","quantity":2})
        response = self.client.get(reverse("cart"))
        self.assertContains(response, "Morango")
        token = self.client.session["checkout_token"]
        response = self.client.post(reverse("checkout"), {"checkout_token":token,"establishment":self.est.pk})
        self.assertEqual(response.status_code,302)
        return Order.objects.get()
    def test_checkout_and_payment(self):
        order = self.buy()
        self.assertEqual(str(order.total),"5.00")
        transition(order.pk,"approve","https://example.com/pix")
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.stock,3)
        with self.assertRaises(ValidationError):
            transition(order.pk,"approve","https://example.com/pix")
        self.client.post(reverse("notify_payment",args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status,Order.Status.ANALYSIS)
        transition(order.pk,"confirm")
        transition(order.pk,"complete")
        order.refresh_from_db()
        self.assertEqual(order.status,Order.Status.COMPLETE)
    def test_isolation(self):
        order = self.buy()
        other=User.objects.create_user("outro")
        Customer.objects.create(user=other,name="Outro")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("order_detail",args=[order.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse("establishment_edit",args=[self.est.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse("management")).status_code,403)
    def test_cancel_restores_stock(self):
        order=self.buy()
        transition(order.pk,"approve","https://example.com/pix")
        transition(order.pk,"cancel")
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.stock,5)
    def test_insufficient_stock(self):
        order=self.buy()
        Product.objects.filter(pk=self.prod.pk).update(stock=1)
        with self.assertRaises(ValidationError): transition(order.pk,"approve","https://example.com/pix")
        order.refresh_from_db()
        self.assertEqual(order.status,Order.Status.REVIEW)
    def test_views(self):
        self.assertEqual(self.client.get(reverse("catalog")).status_code,200)
        self.assertEqual(self.client.get(reverse("profile")).status_code,200)
        self.assertEqual(self.client.get(reverse("orders")).status_code,200)
        staff=User.objects.create_superuser("gestor","test@example.com","test-password")
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("management")).status_code,200)
