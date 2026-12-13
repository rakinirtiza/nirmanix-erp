from decimal import Decimal
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Supplier,
    Material,
    Product,
    BOMItem,
    WorkOrder,
    PurchaseOrder,
    InventoryTransaction,
    QualityInspection,
)


class ManufacturingWorkflowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="operator",
            password="test-password-123",
        )

        # The views now enforce role/model permissions. Test users are created
        # in a separate test database, so setup_roles does not grant them access.
        # Give this operator only the permissions required by these workflow tests.
        required_permissions = Permission.objects.filter(
            content_type__app_label="manufacturing",
            codename__in=[
                "change_workorder",
                "view_workorder",
                "change_purchaseorder",
                "view_purchaseorder",
            ],
        )
        self.user.user_permissions.add(*required_permissions)

        self.client.force_login(self.user)

        self.supplier = Supplier.objects.create(name="Test Supplier")
        self.fabric = Material.objects.create(
            name="Fabric",
            sku="FAB-1",
            unit="meter",
            supplier=self.supplier,
            quantity_on_hand=Decimal("100"),
            reorder_level=Decimal("10"),
            average_unit_cost=Decimal("5"),
        )
        self.product = Product.objects.create(name="Test Shirt", sku="SH-1")
        BOMItem.objects.create(
            product=self.product,
            material=self.fabric,
            quantity_per_unit=Decimal("2"),
        )
        self.order = WorkOrder.objects.create(
            order_no="WO-1",
            product=self.product,
            planned_quantity=10,
            start_date=timezone.localdate(),
            due_date=timezone.localdate() + timedelta(days=3),
            status="released",
        )

    def test_issue_bom_deducts_material_and_creates_ledger(self):
        response = self.client.post(
            reverse("issue_work_order", args=[self.order.pk])
        )
        self.assertRedirects(
            response,
            reverse("records", args=["workorders"]),
        )

        self.fabric.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(self.fabric.quantity_on_hand, Decimal("80"))
        self.assertTrue(self.order.materials_issued)
        self.assertEqual(self.order.status, "in_progress")
        self.assertEqual(
            InventoryTransaction.objects.filter(
                transaction_type="production_issue"
            ).count(),
            1,
        )

    def test_issue_bom_is_blocked_when_material_is_insufficient(self):
        self.fabric.quantity_on_hand = Decimal("5")
        self.fabric.save()

        response = self.client.post(
            reverse("issue_work_order", args=[self.order.pk])
        )

        self.assertRedirects(
            response,
            reverse("records", args=["workorders"]),
        )

        self.fabric.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(self.fabric.quantity_on_hand, Decimal("5"))
        self.assertFalse(self.order.materials_issued)

    def test_purchase_receipt_updates_material_stock(self):
        po = PurchaseOrder.objects.create(
            po_number="PO-1",
            supplier=self.supplier,
            material=self.fabric,
            quantity=Decimal("20"),
            unit_cost=Decimal("6"),
            expected_date=timezone.localdate() + timedelta(days=2),
        )

        response = self.client.post(
            reverse("receive_purchase_order", args=[po.pk]),
            {"receive_quantity": "8"},
        )
        self.assertRedirects(
            response,
            reverse("records", args=["purchaseorders"]),
        )

        self.fabric.refresh_from_db()
        po.refresh_from_db()

        self.assertEqual(self.fabric.quantity_on_hand, Decimal("108"))
        self.assertEqual(po.received_quantity, Decimal("8"))
        self.assertEqual(po.status, "part_received")

    def test_qc_finalization_adds_only_accepted_finished_goods(self):
        self.order.materials_issued = True
        self.order.status = "qc_pending"
        self.order.produced_quantity = 10
        self.order.save()

        QualityInspection.objects.create(
            work_order=self.order,
            inspected_quantity=10,
            accepted_quantity=9,
            rejected_quantity=1,
            result="passed",
        )

        response = self.client.post(
            reverse("finalize_quality", args=[self.order.pk])
        )
        self.assertRedirects(
            response,
            reverse("records", args=["workorders"]),
        )

        self.product.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(self.product.finished_stock, Decimal("9"))
        self.assertEqual(self.order.status, "completed")
        self.assertEqual(self.order.accepted_quantity, 9)
