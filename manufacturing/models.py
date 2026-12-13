from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True


class Supplier(TimeStampedModel):
    name = models.CharField(max_length=150, unique=True)
    contact_person = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    def __str__(self): return self.name


class Material(TimeStampedModel):
    UNIT_CHOICES = [("pcs", "Pieces"), ("kg", "Kilogram"), ("g", "Gram"),
                    ("meter", "Meter"), ("liter", "Liter"), ("roll", "Roll"), ("box", "Box")]
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=50, unique=True)
    barcode = models.CharField(
    max_length=80,
    blank=True,
    db_index=True,
)
    category = models.CharField(max_length=80, default="General")
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default="pcs")
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL)
    quantity_on_hand = models.DecimalField(max_digits=14, decimal_places=3, default=0, validators=[MinValueValidator(0)])
    reorder_level = models.DecimalField(max_digits=14, decimal_places=3, default=0, validators=[MinValueValidator(0)])
    average_unit_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    def __str__(self): return f"{self.name} ({self.sku})"
    @property
    def is_low_stock(self): return self.quantity_on_hand <= self.reorder_level


class Product(TimeStampedModel):
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=50, unique=True)
    barcode = models.CharField(
    max_length=80,
    blank=True,
    db_index=True,
)
    category = models.CharField(max_length=80, default="General")
    unit = models.CharField(max_length=20, default="pcs")
    finished_stock = models.DecimalField(max_digits=14, decimal_places=3, default=0, validators=[MinValueValidator(0)])
    reorder_level = models.DecimalField(max_digits=14, decimal_places=3, default=0, validators=[MinValueValidator(0)])
    selling_price = models.DecimalField(max_digits=14, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    def __str__(self): return f"{self.name} ({self.sku})"


class BOMItem(TimeStampedModel):
    product = models.ForeignKey(Product, related_name="bom_items", on_delete=models.CASCADE)
    material = models.ForeignKey(Material, on_delete=models.PROTECT)
    quantity_per_unit = models.DecimalField(max_digits=14, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    wastage_percent = models.DecimalField(max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    class Meta:
        unique_together = ("product", "material")
        ordering = ["product__name", "material__name"]
    def __str__(self): return f"{self.product} · {self.material}"


class Machine(TimeStampedModel):
    STATUS = [("available", "Available"), ("maintenance", "Under maintenance"), ("inactive", "Inactive")]
    name = models.CharField(max_length=120)
    machine_code = models.CharField(max_length=50, unique=True)
    machine_type = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="available")
    hourly_operating_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    last_maintenance = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    def __str__(self): return f"{self.name} ({self.machine_code})"


class ProductionPlan(TimeStampedModel):
    STATUS = [("draft", "Draft"), ("approved", "Approved"), ("in_progress", "In progress"),
              ("completed", "Completed"), ("cancelled", "Cancelled")]
    plan_no = models.CharField(max_length=40, unique=True)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    planned_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    start_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS, default="draft")
    priority = models.CharField(max_length=10, choices=[("low","Low"),("normal","Normal"),("high","High"),("urgent","Urgent")], default="normal")
    notes = models.TextField(blank=True)
    def __str__(self): return self.plan_no


class WorkOrder(TimeStampedModel):
    STATUS = [("draft","Draft"),("released","Released"),("in_progress","In progress"),
              ("qc_pending","QC pending"),("completed","Completed"),("cancelled","Cancelled")]
    order_no = models.CharField(max_length=40, unique=True)
    plan = models.ForeignKey(ProductionPlan, null=True, blank=True, on_delete=models.SET_NULL, related_name="work_orders")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    machine = models.ForeignKey(Machine, null=True, blank=True, on_delete=models.SET_NULL)
    planned_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    produced_quantity = models.PositiveIntegerField(default=0)
    accepted_quantity = models.PositiveIntegerField(default=0)
    rejected_quantity = models.PositiveIntegerField(default=0)
    start_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS, default="draft")
    materials_issued = models.BooleanField(default=False)
    issued_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    notes = models.TextField(blank=True)

    class Meta:
        permissions = [
            (
                "view_manufacturing_dashboard",
                "Can view manufacturing dashboard"
            ),
            (
                "view_manufacturing_reports",
                "Can view manufacturing reports"
            ),
            (
                "view_financial_dashboard",
                "Can view financial dashboard"
            ),
            (
                "issue_workorder_materials",
                "Can issue materials for work orders"
            ),
            (
                "complete_workorder_production",
                "Can record work order production"
            ),
            (
                "finalize_workorder_quality",
                "Can finalize work order quality"
            ),
            (
                "receive_purchaseorder",
                "Can receive purchase orders"
            ),
        ]

    def __str__(self): return self.order_no


class QualityInspection(TimeStampedModel):
    RESULT = [("pending","Pending"),("passed","Passed"),("failed","Failed"),("conditional","Conditional")]
    work_order = models.ForeignKey(WorkOrder, related_name="inspections", on_delete=models.CASCADE)
    inspected_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    accepted_quantity = models.PositiveIntegerField(default=0)
    rejected_quantity = models.PositiveIntegerField(default=0)
    result = models.CharField(max_length=20, choices=RESULT, default="pending")
    inspection_date = models.DateField(default=timezone.localdate)
    inspector = models.CharField(max_length=120, blank=True)
    remarks = models.TextField(blank=True)
    def __str__(self): return f"{self.work_order.order_no} · {self.get_result_display()}"


class PurchaseOrder(TimeStampedModel):
    STATUS = [("draft","Draft"),("ordered","Ordered"),("part_received","Partially received"),
              ("received","Received"),("cancelled","Cancelled")]
    po_number = models.CharField(max_length=40, unique=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    material = models.ForeignKey(Material, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=14, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    received_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(0)])
    order_date = models.DateField(default=timezone.localdate)
    expected_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="draft")
    notes = models.TextField(blank=True)
    def __str__(self): return self.po_number
    @property
    def balance_quantity(self): return self.quantity - self.received_quantity


class InventoryTransaction(TimeStampedModel):
    TYPE = [("purchase_in","Purchase receipt"),("production_issue","Production issue"),
            ("finished_in","Finished goods receipt"),("adjustment_in","Positive adjustment"),
            ("adjustment_out","Negative adjustment")]
    transaction_type = models.CharField(max_length=24, choices=TYPE)
    material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    reference = models.CharField(max_length=80, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    def __str__(self): return f"{self.get_transaction_type_display()} · {self.quantity}"


class ProductionCost(TimeStampedModel):
    work_order = models.OneToOneField(WorkOrder, related_name="cost_record", on_delete=models.CASCADE)
    material_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    labor_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    overhead_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    @property
    def total_cost(self): return self.material_cost + self.labor_cost + self.overhead_cost
    @property
    def unit_cost(self):
        qty = self.work_order.accepted_quantity or self.work_order.produced_quantity
        return self.total_cost / qty if qty else Decimal("0.00")
    def __str__(self): return f"Cost · {self.work_order.order_no}"


class MachineMaintenance(TimeStampedModel):
    STATUS = [("scheduled","Scheduled"),("in_progress","In progress"),("completed","Completed")]
    machine = models.ForeignKey(Machine, related_name="maintenance_jobs", on_delete=models.CASCADE)
    maintenance_type = models.CharField(max_length=100)
    scheduled_date = models.DateField()
    completed_date = models.DateField(null=True, blank=True)
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS, default="scheduled")
    notes = models.TextField(blank=True)
    def __str__(self): return f"{self.machine.machine_code} · {self.maintenance_type}"


class Sale(TimeStampedModel):
    STATUS = [("confirmed", "Confirmed"), ("pending", "Pending"), ("cancelled", "Cancelled")]

    invoice_no = models.CharField(max_length=40, unique=True)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="sales")
    customer_name = models.CharField(max_length=150, blank=True)
    quantity = models.DecimalField(
        max_digits=14, decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))]
    )
    unit_price = models.DecimalField(
        max_digits=14, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    sale_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=20, choices=STATUS, default="confirmed")
    notes = models.TextField(blank=True)

    @property
    def total_amount(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return self.invoice_no


class OperatingExpense(TimeStampedModel):
    CATEGORY = [
        ("rent", "Rent"),
        ("utilities", "Utilities"),
        ("salary", "Salary"),
        ("transport", "Transport"),
        ("marketing", "Marketing"),
        ("maintenance", "Maintenance"),
        ("office", "Office Expense"),
        ("other", "Other"),
    ]

    category = models.CharField(max_length=30, choices=CATEGORY, default="other")
    description = models.CharField(max_length=200)
    amount = models.DecimalField(
        max_digits=14, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )
    expense_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.get_category_display()} - {self.amount}"
