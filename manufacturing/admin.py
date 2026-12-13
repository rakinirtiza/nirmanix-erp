from django.contrib import admin
from .models import (
    Supplier, Material, Product, BOMItem, Machine, ProductionPlan,
    WorkOrder, QualityInspection, PurchaseOrder, InventoryTransaction,
    ProductionCost, MachineMaintenance, Sale, OperatingExpense
)


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "quantity_on_hand", "unit", "reorder_level", "supplier")
    search_fields = ("sku", "name")
    list_filter = ("category", "unit", "is_active")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "finished_stock", "selling_price", "is_active")
    search_fields = ("sku", "name")


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = ("order_no", "product", "planned_quantity", "produced_quantity", "status", "due_date")
    list_filter = ("status", "start_date", "due_date")
    search_fields = ("order_no", "product__name")


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ("invoice_no", "product", "customer_name", "quantity", "unit_price", "sale_date", "status")
    list_filter = ("status", "sale_date")
    search_fields = ("invoice_no", "product__name", "customer_name")
    date_hierarchy = "sale_date"


@admin.register(OperatingExpense)
class OperatingExpenseAdmin(admin.ModelAdmin):
    list_display = ("description", "category", "amount", "expense_date", "reference")
    list_filter = ("category", "expense_date")
    search_fields = ("description", "reference")
    date_hierarchy = "expense_date"


admin.site.register([
    Supplier, BOMItem, Machine, ProductionPlan, QualityInspection,
    PurchaseOrder, InventoryTransaction, ProductionCost, MachineMaintenance
])
