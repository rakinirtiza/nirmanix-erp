from decimal import Decimal
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from manufacturing.models import (Supplier, Material, Product, BOMItem, Machine,
    ProductionPlan, WorkOrder, PurchaseOrder)

class Command(BaseCommand):
    help = "Create sample garment manufacturing data (safe to run more than once)."
    def handle(self, *args, **kwargs):
        supplier, _ = Supplier.objects.get_or_create(name="Dhaka Textile Supply",
            defaults={"contact_person":"Demo Contact","phone":"01700000000","email":"supplier@example.com"})
        sample_materials = [
            ("RM-FAB-001","Cotton Fabric","meter","1500","100","120"),
            ("RM-BTN-001","Shirt Buttons","pcs","5000","500","2"),
            ("RM-THR-001","Sewing Thread","roll","200","20","45"),
            ("RM-LBL-001","Brand Label","pcs","1000","100","3"),
        ]
        materials = {}
        for sku,name,unit,stock,reorder,cost in sample_materials:
            m,_ = Material.objects.get_or_create(sku=sku, defaults={"name":name,"unit":unit,
                "supplier":supplier,"quantity_on_hand":Decimal(stock),"reorder_level":Decimal(reorder),
                "average_unit_cost":Decimal(cost)})
            materials[sku] = m
        product,_ = Product.objects.get_or_create(sku="FG-SHIRT-001", defaults={
            "name":"Basic Cotton Shirt","category":"Garments","unit":"pcs","selling_price":Decimal("650"),
            "finished_stock":Decimal("25"),"reorder_level":Decimal("20")})
        bom = [("RM-FAB-001","1.5000"),("RM-BTN-001","6.0000"),("RM-THR-001","0.0500"),("RM-LBL-001","1.0000")]
        for sku,qty in bom:
            BOMItem.objects.get_or_create(product=product,material=materials[sku],
                defaults={"quantity_per_unit":Decimal(qty),"wastage_percent":Decimal("2.00")})
        machine,_ = Machine.objects.get_or_create(machine_code="SEW-01",defaults={"name":"Industrial Sewing Machine","machine_type":"Sewing","hourly_operating_cost":Decimal("180")})
        today = timezone.localdate()
        plan,_ = ProductionPlan.objects.get_or_create(plan_no="PLAN-DEMO-001",defaults={
            "product":product,"planned_quantity":100,"start_date":today,"due_date":today+timedelta(days=7),
            "status":"approved","priority":"normal"})
        WorkOrder.objects.get_or_create(order_no="WO-DEMO-001",defaults={
            "plan":plan,"product":product,"machine":machine,"planned_quantity":100,
            "start_date":today,"due_date":today+timedelta(days=5),"status":"released"})
        PurchaseOrder.objects.get_or_create(po_number="PO-DEMO-001",defaults={
            "supplier":supplier,"material":materials["RM-FAB-001"],"quantity":Decimal("500"),
            "unit_cost":Decimal("120"),"order_date":today,"expected_date":today+timedelta(days=5),"status":"ordered"})
        self.stdout.write(self.style.SUCCESS("Demo data is ready. No duplicate sample records were created."))
