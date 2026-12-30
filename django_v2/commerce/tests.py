from django.test import TestCase
import json
from django.contrib.auth.models import User
from django.urls import reverse
from django.core.exceptions import ValidationError
from .models import Category, Customer, Establishment, Product, Order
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
        self.assertEqual(self.prod.stock,5)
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
    def test_cancel_leaves_legacy_stock_unchanged(self):
        order=self.buy()
        transition(order.pk,"approve","https://example.com/pix")
        transition(order.pk,"cancel")
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.stock,5)
    def test_checkout_and_approval_without_stock(self):
        Product.objects.filter(pk=self.prod.pk).update(stock=0)
        order = self.buy()
        transition(order.pk, "approve", "https://example.com/pix")
        order.refresh_from_db()
        self.prod.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAYMENT)
        self.assertEqual(self.prod.stock, 0)
    def test_views(self):
        self.assertEqual(self.client.get(reverse("catalog")).status_code,200)
        self.assertEqual(self.client.get(reverse("profile")).status_code,200)
        self.assertEqual(self.client.get(reverse("orders")).status_code,200)
        staff=User.objects.create_superuser("gestor","test@example.com","test-password")
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("management")).status_code,200)

    def test_catalog_shows_active_products_without_stock_quantity(self):
        Product.objects.create(name="Sem estoque", sku="ZERO", price="2.50", stock=0)
        Product.objects.create(name="Produto inativo", sku="OFF", price="2.50", stock=9, active=False)
        response = self.client.get(reverse("catalog"))
        self.assertContains(response, "Morango")
        self.assertNotContains(response, "unidades disponíveis")
        self.assertNotContains(response, "data-stock")
        self.assertContains(response, "Sem estoque")
        self.assertNotContains(response, "Produto inativo")
        self.assertNotContains(response, "Gestão")
        self.assertContains(response, "Meus pedidos")

    def test_category_filters_and_quick_add(self):
        self.prod.category = Category.objects.get(pk="fruit")
        self.prod.save()
        creamy = Product.objects.create(name="Chocolate", sku="CHO", price="4.00", stock=9, category=Category.objects.get(pk="creamy"))
        response = self.client.get(reverse("catalog"), {"categoria":"fruit"})
        self.assertContains(response, "Morango")
        self.assertNotContains(response, "Chocolate")
        self.assertContains(self.client.get(reverse("catalog"), {"categoria":"creamy"}), creamy.name)
        limited = Category.objects.create(name="Especiais")
        Product.objects.create(name="Edição especial", price="5.00", category=limited)
        response = self.client.get(reverse("catalog"), {"categoria": limited.pk})
        self.assertContains(response, "Especiais")
        self.assertContains(response, "Edição especial")
        self.assertNotContains(response, "Morango")
        response = self.client.post(reverse("cart_update", args=[self.prod.pk]), {"action":"add", "quantity":"1", "categoria":"fruit", "q":"Morang"})
        self.assertRedirects(response, "/?q=Morang&categoria=fruit")
        self.assertEqual(self.client.session["cart"][str(self.prod.pk)], 1)

    def test_establishment_selection_is_private_and_used_in_checkout(self):
        second = Establishment.objects.create(customer=self.customer, name="Filial", address="Rua B")
        other_user = User.objects.create_user("outra_loja")
        other_customer = Customer.objects.create(user=other_user, name="Outro")
        foreign = Establishment.objects.create(customer=other_customer, name="Privado", address="Rua C")
        url = reverse("select_establishment")
        self.assertEqual(self.client.post(url, {"establishment":foreign.pk}).status_code, 404)
        self.assertRedirects(self.client.post(url, {"establishment":second.pk}), reverse("catalog"))
        self.assertEqual(self.client.get(reverse("catalog")).context["selected_establishment"], second.pk)
        self.assertEqual(self.client.get(reverse("cart")).context["selected_establishment"], second.pk)

    def test_ajax_cart_quantity_total_and_checkout_token(self):
        url = reverse("cart_update",args=[self.prod.pk])
        headers = {"HTTP_X_REQUESTED_WITH":"XMLHttpRequest"}
        r = self.client.post(url, {"action":"set","quantity":2,"source":"catalog"}, **headers)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["quantity"],2)
        self.assertEqual(r.json()["count"],1)
        self.assertContains(self.client.get(reverse("catalog")), 'data-confirmed="2"')
        self.client.get(reverse("cart"))
        old_token = self.client.session["checkout_token"]
        r = self.client.post(url, {"action":"set","quantity":3,"source":"cart"}, **headers)
        self.assertEqual(r.json()["total"],"7.50")
        self.assertEqual(r.json()["items"][str(self.prod.pk)]["quantity"],3)
        self.assertNotEqual(r.json()["checkout_token"],old_token)
        self.assertEqual(self.client.session["checkout_token"], r.json()["checkout_token"])
        r = self.client.post(url, {"action":"set","quantity":6,"source":"cart"}, **headers)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["quantity"],6)
        self.assertNotIn("stock", r.json())
        self.assertNotIn("stock", r.json()["items"][str(self.prod.pk)])
        r = self.client.post(url, {"action":"set","quantity":10000,"source":"cart"}, **headers)
        self.assertEqual(r.status_code,400)
        self.assertEqual(r.json()["quantity"],6)
        r = self.client.post(url, {"action":"set","quantity":0,"source":"cart"}, **headers)
        self.assertEqual(r.json()["count"],0)
        self.assertEqual(r.json()["total"],"0")
        self.assertEqual(self.client.session["cart"],{})

    def test_ajax_cart_ignores_stock_and_keeps_permissions(self):
        url = reverse("cart_update",args=[self.prod.pk])
        headers = {"HTTP_X_REQUESTED_WITH":"XMLHttpRequest"}
        self.client.post(url, {"action":"set","quantity":5,"source":"catalog"}, **headers)
        Product.objects.filter(pk=self.prod.pk).update(stock=2)
        r = self.client.post(url, {"action":"set","quantity":4,"source":"cart"}, **headers)
        self.assertEqual(r.status_code,200)
        self.assertTrue(r.json()["valid"])
        r = self.client.post(url, {"action":"set","quantity":2,"source":"cart"}, **headers)
        self.assertTrue(r.json()["valid"])
        r = self.client.post(url, {"action":"bogus","quantity":0,"source":"cart"}, **headers)
        self.assertEqual(r.status_code,400)
        self.assertEqual(r.json()["quantity"],2)
        staff = User.objects.create_superuser("ajaxstaff","test@example.com","test-password")
        self.client.force_login(staff)
        self.assertEqual(self.client.post(url, {"action":"set","quantity":1}, **headers).status_code,403)

    def test_batch_cart_saves_multiple_quantities_and_server_totals(self):
        other = Product.objects.create(name="Uva", price="4.25", stock=0)
        url = reverse("cart_batch")
        def batch(changes):
            return self.client.post(url, json.dumps({"changes": changes, "source": "cart"}),
                                    content_type="application/json", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        response = batch({str(self.prod.pk): 7, str(other.pk): 3})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["quantities"], {str(self.prod.pk):7, str(other.pk):3})
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["total"], "30.25")
        self.assertTrue(data["valid"])
        self.assertEqual(data["checkout_token"], self.client.session["checkout_token"])
        old_token = data["checkout_token"]
        response = batch({str(self.prod.pk):0, str(other.pk):4})
        self.assertEqual(response.json()["quantities"], {str(other.pk):4})
        self.assertEqual(response.json()["total"], "17.00")
        self.assertNotEqual(response.json()["checkout_token"], old_token)
        self.assertEqual(self.client.session["cart"], {str(other.pk):4})

    def test_batch_rejects_invalid_quantities_inactive_products_and_staff(self):
        inactive = Product.objects.create(name="Inativo", price="2.00", active=False)
        url = reverse("cart_batch")
        def batch(changes):
            return self.client.post(url, json.dumps({"changes": changes}), content_type="application/json")
        self.assertEqual(batch({str(self.prod.pk):2}).status_code, 200)
        for changes in ({str(self.prod.pk):10000}, {str(self.prod.pk):True}, {str(self.prod.pk):3,str(inactive.pk):2}, {"not-id":1}):
            response = batch(changes)
            self.assertEqual(response.status_code,400)
            self.assertEqual(response.json()["quantities"],{str(self.prod.pk):2})
        staff = User.objects.create_superuser("batchstaff","batch@example.com","test-password")
        self.client.force_login(staff)
        self.assertEqual(batch({str(self.prod.pk):1}).status_code,403)

    def test_local_catalog_only_available_when_full_catalog_loaded(self):
        fruit = Category.objects.get(pk="fruit")
        self.prod.category = fruit
        self.prod.save()
        self.assertContains(self.client.get(reverse("catalog")), 'data-local-catalog="true"')
        self.assertContains(self.client.get(reverse("catalog")), 'data-category-id="fruit"')
        self.assertNotContains(self.client.get(reverse("catalog"), {"categoria":"fruit"}), 'data-local-catalog="true"')
        self.assertNotContains(self.client.get(reverse("catalog"), {"q":"Morango"}), 'data-local-catalog="true"')
        for i in range(24):
            Product.objects.create(name=f"Sabor {i}", price="2.50")
        self.assertNotContains(self.client.get(reverse("catalog")), 'data-local-catalog="true"')

    def test_ajax_establishment_and_cart_fallback(self):
        r = self.client.post(reverse("select_establishment"), {"establishment":self.est.pk}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.json()["selected"], self.est.pk)
        url = reverse("cart_update",args=[self.prod.pk])
        self.assertRedirects(self.client.post(url,{"action":"add","quantity":1,"source":"cart"}),reverse("cart"))
        self.assertRedirects(self.client.post(url,{"action":"decrease","quantity":1,"source":"catalog"}),reverse("catalog"))
        self.assertFalse(self.client.session["cart"])

    def test_logins_separate_and_permissions_enforced(self):
        self.client.logout()
        staff = User.objects.create_superuser("gestor2", "gestor@example.com", "staff-password")
        self.assertRedirects(self.client.get(reverse("catalog")), reverse("customer_login") + "?next=/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("management")), reverse("management_login") + "?next=/gestao/", fetch_redirect_response=False)
        response = self.client.post(reverse("customer_login"), {"username":staff.username,"password":"staff-password"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(reverse("management_login"), {"username":self.user.username,"password":"test-password"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(reverse("customer_login"), {"username":self.user.username,"password":"test-password","next":"/gestao/"})
        self.assertRedirects(response, reverse("catalog"))
        self.assertEqual(self.client.get(reverse("management")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 403)
        self.assertEqual(self.client.get(reverse("management_login")).status_code, 403)
        self.client.post(reverse("logout"))
        response = self.client.post(reverse("management_login"), {"username":staff.username,"password":"staff-password","next":"/cart/"})
        self.assertRedirects(response, reverse("management"))
        self.assertEqual(self.client.get(reverse("cart")).status_code, 403)
        self.assertEqual(self.client.get(reverse("orders")).status_code, 403)
        self.assertEqual(self.client.get(reverse("customer_login")).status_code, 403)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("management_login"))

    def test_inactive_customer_cannot_login(self):
        self.customer.active = False
        self.customer.save()
        self.client.logout()
        response = self.client.post(reverse("customer_login"), {"username":self.user.username,"password":"test-password"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)


class ProductPhotoTests(TestCase):
    def test_upload_persists_cloudinary_url(self):
        import io
        import os
        from PIL import Image
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .admin import ProductAdminForm

        buffer = io.BytesIO()
        Image.new("RGB", (10, 10), "orange").save(buffer, format="PNG")
        image = SimpleUploadedFile("foto.png", buffer.getvalue(), content_type="image/png")
        with patch.dict(os.environ, {"CLOUDINARY_CLOUD_NAME":"test", "CLOUDINARY_API_KEY":"test", "CLOUDINARY_API_SECRET":"test"}):
            with patch("cloudinary.uploader.upload", return_value={"secure_url":"https://res.cloudinary.com/test/image/upload/foto.png"}) as upload:
                form = ProductAdminForm({"name":"Limão", "price":"3.00","active":True, "image_url":""}, {"image_upload":image})
                self.assertTrue(form.is_valid(), form.errors)
                product = form.save()
                self.assertEqual(product.image_url, "https://res.cloudinary.com/test/image/upload/foto.png")
                upload.assert_called_once()
        user = User.objects.create_user("cliente_foto")
        Customer.objects.create(user=user, name="Cliente")
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("catalog")), product.thumbnail_url)
        self.assertIn("f_auto,q_auto,c_limit,w_560", product.thumbnail_url)

    def test_admin_product_form_in_portuguese(self):
        staff = User.objects.create_superuser("adminfoto", "foto@example.com", "long-password-for-test")
        self.client.force_login(staff)
        response = self.client.get(reverse("admin:commerce_product_add"))
        self.assertContains(response, "Foto do produto")
        self.assertNotContains(response, "Estoque disponível")
        self.assertNotContains(response, 'name="sku"')
        self.assertContains(response, "add_id_category")
        self.assertContains(response, 'type="file"')
        self.assertContains(self.client.get(reverse("admin:index")), "Produtos")
        self.assertContains(self.client.get(reverse("admin:index")), "Clientes")
        self.assertContains(self.client.get(reverse("admin:index")), "Categorias")

    def test_admin_creates_category_and_product_without_sku_or_stock(self):
        staff = User.objects.create_superuser("admincatalog", "catalog@example.com", "long-password-for-test")
        self.client.force_login(staff)
        response = self.client.post(reverse("admin:commerce_category_add"), {"name": "Zero açúcar", "_save": "Salvar"})
        self.assertEqual(response.status_code, 302)
        category = Category.objects.get(name="Zero açúcar")
        response = self.client.post(reverse("admin:commerce_product_add"), {"name": "Uva", "category": category.pk, "price": "3.00", "active": "on", "_save": "Salvar"})
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(name="Uva")
        self.assertTrue(product.sku.startswith("SC-"))
        self.assertEqual(product.stock, 0)
        self.assertEqual(product.category, category)
        old_sku = product.sku
        response = self.client.post(reverse("admin:commerce_product_change", args=[product.pk]), {"name": "Uva Premium", "category": category.pk, "price": "3.50", "active": "on", "_save": "Salvar"})
        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertEqual(product.sku, old_sku)
        second = Product.objects.create(name="Uva 2", price="3.00")
        self.assertNotEqual(second.sku, old_sku)


class PWATests(TestCase):
    def test_manifest_and_worker_are_public(self):
        response = self.client.get(reverse("pwa_manifest"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        manifest = response.json()
        self.assertEqual(manifest["name"], "Sacolícia Client")
        self.assertEqual(manifest["start_url"], reverse("customer_login"))
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual({icon["sizes"] for icon in manifest["icons"]}, {"192x192", "512x512"})
        worker = self.client.get(reverse("pwa_worker"))
        self.assertEqual(worker.status_code, 200)
        self.assertEqual(worker["Service-Worker-Allowed"], "/")
        self.assertContains(worker, 'req.method !== "GET"')
        self.assertNotContains(worker, "caches.open")

    def test_customer_only_advertises_install(self):
        self.assertContains(self.client.get(reverse("customer_login")), 'rel="manifest"')
        self.assertContains(self.client.get(reverse("customer_login")), "summer-banner.webp")
        self.assertContains(self.client.get(reverse("customer_login")), "Mostrar senha")
        self.assertNotContains(self.client.get(reverse("management_login")), 'rel="manifest"')
