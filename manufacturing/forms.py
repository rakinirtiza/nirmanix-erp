
from decimal import Decimal
from django import forms
from . import models


class StyledModelForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            old = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = (
                old + " form-control"
            ).strip()

            if isinstance(field.widget, forms.DateInput):
                field.widget.attrs["type"] = "date"

            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs.setdefault("rows", 3)


class SupplierForm(StyledModelForm):
    class Meta:
        model = models.Supplier
        fields = [
            "name", "contact_person", "phone",
            "email", "address", "is_active"
        ]


# STOCK IS CONTROLLED BY PURCHASE RECEIVING
class MaterialForm(StyledModelForm):
    class Meta:
        model = models.Material
        fields = [
    "name", "sku", "barcode", "category", "unit",
    "supplier", "reorder_level", "is_active"
]


# FINISHED STOCK IS CONTROLLED BY QUALITY FINALIZATION
class ProductForm(StyledModelForm):
    class Meta:
        model = models.Product
        fields = [
    "name", "sku", "barcode", "category", "unit",
    "reorder_level", "selling_price", "is_active"
]


class BOMItemForm(StyledModelForm):
    class Meta:
        model = models.BOMItem
        fields = [
            "product", "material",
            "quantity_per_unit", "wastage_percent"
        ]


class MachineForm(StyledModelForm):
    class Meta:
        model = models.Machine
        fields = [
            "name", "machine_code", "machine_type",
            "status", "hourly_operating_cost",
            "last_maintenance", "notes"
        ]


class ProductionPlanForm(StyledModelForm):
    class Meta:
        model = models.ProductionPlan
        fields = [
            "plan_no", "product", "planned_quantity",
            "start_date", "due_date",
            "status", "priority", "notes"
        ]


# PRODUCTION STATUS AND OUTPUT ARE CONTROLLED BY WORKFLOW
class WorkOrderForm(StyledModelForm):

    class Meta:
        model = models.WorkOrder
        fields = [
            "order_no", "plan", "product", "machine",
            "planned_quantity", "start_date",
            "due_date", "notes"
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Prevent changing production-critical data
        # after materials have been issued.
        if self.instance.pk and self.instance.materials_issued:
            protected = [
                "plan", "product", "machine",
                "planned_quantity", "start_date", "due_date"
            ]

            for name in protected:
                self.fields[name].disabled = True

    def clean(self):
        cleaned = super().clean()

        plan = cleaned.get("plan")
        product = cleaned.get("product")

        if plan and product and plan.product_id != product.pk:
            self.add_error(
                "product",
                "Product must match the selected production plan."
            )

        start = cleaned.get("start_date")
        due = cleaned.get("due_date")

        if start and due and due < start:
            self.add_error(
                "due_date",
                "Due date cannot be before start date."
            )

        return cleaned


class QualityInspectionForm(StyledModelForm):

    class Meta:
        model = models.QualityInspection
        fields = [
            "work_order", "inspected_quantity",
            "accepted_quantity", "rejected_quantity",
            "result", "inspection_date",
            "inspector", "remarks"
        ]

    def clean(self):
        cleaned = super().clean()

        work_order = cleaned.get("work_order")
        inspected = cleaned.get("inspected_quantity")
        accepted = cleaned.get("accepted_quantity")
        rejected = cleaned.get("rejected_quantity")

        if work_order and work_order.status != "qc_pending":
            self.add_error(
                "work_order",
                "Only work orders awaiting QC can be inspected."
            )

        if inspected is not None and accepted is not None and rejected is not None:

            if accepted + rejected != inspected:
                self.add_error(
                    None,
                    "Accepted quantity + Rejected quantity must equal Inspected quantity."
                )

            if accepted + rejected > inspected:
                self.add_error(
                    "inspected_quantity",
                    "Inspection quantities cannot exceed inspected quantity."
                )

        if work_order and inspected is not None:
            if inspected != work_order.produced_quantity:
                self.add_error(
                    "inspected_quantity",
                    "Inspected quantity must match produced quantity."
                )

        return cleaned


class PurchaseOrderForm(StyledModelForm):

    class Meta:
        model = models.PurchaseOrder
        fields = [
            "po_number", "supplier", "material",
            "quantity", "unit_cost", "order_date",
            "expected_date", "status", "notes"
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk and self.instance.received_quantity > 0:
            protected = [
                "supplier", "material",
                "quantity", "unit_cost", "order_date"
            ]

            for name in protected:
                self.fields[name].disabled = True

    def clean(self):
        cleaned = super().clean()

        quantity = cleaned.get("quantity")
        status = cleaned.get("status")

        received = (
            self.instance.received_quantity
            if self.instance.pk
            else Decimal("0")
        )

        if quantity is not None and received > quantity:
            self.add_error(
                "quantity",
                "Order quantity cannot be less than already received quantity."
            )

        if quantity is not None and status == "received" and received < quantity:
            self.add_error(
                "status",
                "Receive the full quantity before setting status to Received."
            )

        if status == "part_received":
            if quantity is None or not (0 < received < quantity):
                self.add_error(
                    "status",
                    "Partially received status requires a partial receipt."
                )

        if status == "ordered" and received > 0:
            self.add_error(
                "status",
                "This order already has received stock. Use Partially received."
            )

        if status == "draft" and received > 0:
            self.add_error(
                "status",
                "An order with received stock cannot return to Draft."
            )

        return cleaned


class ProductionCostForm(StyledModelForm):

    class Meta:
        model = models.ProductionCost
        fields = [
            "work_order", "material_cost",
            "labor_cost", "overhead_cost", "notes"
        ]

    def clean(self):
        cleaned = super().clean()

        for name in [
            "material_cost", "labor_cost", "overhead_cost"
        ]:
            value = cleaned.get(name)

            if value is not None and value < 0:
                self.add_error(
                    name,
                    "Cost cannot be negative."
                )

        return cleaned


class MachineMaintenanceForm(StyledModelForm):
    class Meta:
        model = models.MachineMaintenance
        fields = [
            "machine", "maintenance_type",
            "scheduled_date", "completed_date",
            "cost", "status", "notes"
        ]
