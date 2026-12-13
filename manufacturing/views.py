import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_CEILING
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F, Sum, Count, Q
from django.db.models.functions import TruncMonth
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.exceptions import PermissionDenied
from . import models, forms

REGISTRY = {
    "products": ("Finished Products", models.Product, forms.ProductForm,
    ["sku", "barcode", "name", "category", "finished_stock", "unit", "selling_price", "is_active"]),
"materials": ("Raw Materials", models.Material, forms.MaterialForm,
    ["sku", "barcode", "name", "category", "quantity_on_hand", "unit", "reorder_level", "supplier"]),
    "bom": ("Bill of Materials", models.BOMItem, forms.BOMItemForm,
        ["product","material","quantity_per_unit","wastage_percent"]),
    "suppliers": ("Suppliers", models.Supplier, forms.SupplierForm,
        ["name","contact_person","phone","email","is_active"]),
    "machines": ("Machines", models.Machine, forms.MachineForm,
        ["machine_code","name","machine_type","status","hourly_operating_cost"]),
    "plans": ("Production Planning", models.ProductionPlan, forms.ProductionPlanForm,
        ["plan_no","product","planned_quantity","start_date","due_date","priority","status"]),
    "workorders": ("Work Orders", models.WorkOrder, forms.WorkOrderForm,
        ["order_no","product","machine","planned_quantity","produced_quantity","start_date","due_date","status","materials_issued"]),
    "quality": ("Quality Control", models.QualityInspection, forms.QualityInspectionForm,
        ["work_order","inspected_quantity","accepted_quantity","rejected_quantity","result","inspection_date","inspector"]),
    "purchaseorders": ("Purchase Orders", models.PurchaseOrder, forms.PurchaseOrderForm,
        ["po_number","supplier","material","quantity","received_quantity","unit_cost","expected_date","status"]),
    "costing": ("Production Costing", models.ProductionCost, forms.ProductionCostForm,
        ["work_order","material_cost","labor_cost","overhead_cost"]),
    "maintenance": ("Machine Maintenance", models.MachineMaintenance, forms.MachineMaintenanceForm,
        ["machine","maintenance_type","scheduled_date","completed_date","cost","status"]),
}
def _require_permission(request, codename, fallback_codenames=()):
    """Enforce a dedicated permission, with a standard model-permission fallback."""
    permission_codes = (codename, *fallback_codenames)

    if not any(
        request.user.has_perm(f"manufacturing.{code}")
        for code in permission_codes
    ):
        raise PermissionDenied(
            "You do not have permission to perform this action."
        )

def _display(obj, field_name):
    field = obj._meta.get_field(field_name)
    value = getattr(obj, field_name)
    if field.choices:
        return getattr(obj, f"get_{field_name}_display")()
    if field.is_relation:
        return str(value) if value else "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return value if value not in (None, "") else "—"

@login_required
def dashboard(request):
    _require_permission(
        request,
        "view_manufacturing_dashboard",
        ("view_workorder", "view_product", "view_material"),
    )

    today = timezone.localdate()

    # =====================================
    # BASIC DASHBOARD INFORMATION
    # =====================================

    recent_orders = (
        models.WorkOrder.objects
        .select_related("product")
        .order_by("-created_at")[:7]
    )

    product_count = models.Product.objects.count()
    material_count = models.Material.objects.count()

    active_orders = models.WorkOrder.objects.exclude(
        status__in=["completed", "cancelled"]
    ).count()

    completed_orders = models.WorkOrder.objects.filter(
        status="completed"
    ).count()

    low_materials = models.Material.objects.filter(
        quantity_on_hand__lte=F("reorder_level")
    ).order_by("quantity_on_hand")[:6]

    low_material_count = models.Material.objects.filter(
        quantity_on_hand__lte=F("reorder_level")
    ).count()

    # =====================================
    # PRODUCTION EFFICIENCY
    # =====================================

    completed_data = models.WorkOrder.objects.filter(
        status="completed"
    ).aggregate(
        planned=Sum("planned_quantity"),
        produced=Sum("produced_quantity"),
        accepted=Sum("accepted_quantity"),
        rejected=Sum("rejected_quantity"),
    )

    planned_quantity = completed_data["planned"] or 0
    produced_quantity = completed_data["produced"] or 0
    accepted_quantity = completed_data["accepted"] or 0
    rejected_quantity = completed_data["rejected"] or 0

    production_efficiency = (
        (produced_quantity / planned_quantity) * 100
        if planned_quantity else 0
    )

    rejection_rate = (
        (rejected_quantity / produced_quantity) * 100
        if produced_quantity else 0
    )

    # =====================================
    # DAILY PRODUCTION OUTPUT
    # =====================================

    daily_output = models.WorkOrder.objects.filter(
        status="completed",
        completed_at__date=today
    ).aggregate(
        total=Sum("produced_quantity")
    )["total"] or 0

    # =====================================
    # INVENTORY VALUATION
    # =====================================

    material_value = sum(
        (
            material.quantity_on_hand *
            material.average_unit_cost
        )
        for material in models.Material.objects.all()
    )

    finished_goods_value = sum(
        (
            product.finished_stock *
            product.selling_price
        )
        for product in models.Product.objects.all()
    )

    inventory_value = material_value + finished_goods_value

    # =====================================
    # PURCHASE SUMMARY
    # =====================================

    purchase_orders = models.PurchaseOrder.objects.all()

    total_purchase_orders = purchase_orders.count()

    pending_purchase_orders = purchase_orders.filter(
        status__in=["ordered", "part_received"]
    ).count()

    purchase_value = sum(
        (po.received_quantity * po.unit_cost)
        for po in purchase_orders
    )

    # =====================================
    # PRODUCTION COST SUMMARY
    # =====================================

    production_costs = models.ProductionCost.objects.all()

    total_production_cost = sum(
        (cost.total_cost for cost in production_costs),
        Decimal("0.00")
    )

    # =====================================
    # SALES, OPERATING EXPENSES AND PROFIT & LOSS
    # =====================================

    confirmed_sales = models.Sale.objects.filter(status="confirmed")
    total_revenue = sum(
        (sale.total_amount for sale in confirmed_sales),
        Decimal("0.00")
    )

    operating_expenses = models.OperatingExpense.objects.all()
    total_operating_expenses = operating_expenses.aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    gross_profit = total_revenue - total_production_cost
    net_profit = gross_profit - total_operating_expenses

    # Monthly revenue and operating expense chart (last 12 months with activity)
    # Calculate monthly sales value in Python to avoid relying on a model property
    sales_by_month = {}
    for sale in confirmed_sales:
        month_key = sale.sale_date.strftime("%Y-%m")
        sales_by_month[month_key] = sales_by_month.get(month_key, Decimal("0.00")) + sale.total_amount

    expenses_by_month = {}
    for expense in operating_expenses:
        month_key = expense.expense_date.strftime("%Y-%m")
        expenses_by_month[month_key] = expenses_by_month.get(month_key, Decimal("0.00")) + expense.amount

    finance_month_keys = sorted(set(sales_by_month) | set(expenses_by_month))[-12:]
    finance_chart = {
        "labels": [
            timezone.datetime.strptime(key, "%Y-%m").strftime("%b %Y")
            for key in finance_month_keys
        ],
        "revenue": [float(sales_by_month.get(key, 0)) for key in finance_month_keys],
        "expenses": [float(expenses_by_month.get(key, 0)) for key in finance_month_keys],
    }

    # =====================================
    # MACHINE STATUS SUMMARY
    # =====================================

    total_machines = models.Machine.objects.count()

    available_machines = models.Machine.objects.filter(
        status="available"
    ).count()

    maintenance_machines = models.Machine.objects.filter(
        status="maintenance"
    ).count()

    # =====================================
    # PRODUCTION TARGET VS ACTUAL
    # Counts approved, in-progress and completed plans.
    # Actual output includes work orders awaiting QC or completed.
    # =====================================

    eligible_plan_statuses = ["approved", "in_progress", "completed"]

    production_target = (
        models.ProductionPlan.objects
        .filter(status__in=eligible_plan_statuses)
        .aggregate(total=Sum("planned_quantity"))["total"] or 0
    )

    actual_production = (
        models.WorkOrder.objects
        .filter(
            plan__status__in=eligible_plan_statuses,
            status__in=["qc_pending", "completed"]
        )
        .aggregate(total=Sum("produced_quantity"))["total"] or 0
    )

    remaining_production = max(production_target - actual_production, 0)

    production_achievement = (
        (actual_production / production_target) * 100
        if production_target else 0
    )

    # =====================================
    # WORK ORDER STATUS CHART
    # =====================================

    status_display = dict(models.WorkOrder.STATUS)

    status_rows = (
        models.WorkOrder.objects
        .values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    )

    status_chart = {
        "labels": [
            status_display.get(row["status"], row["status"])
            for row in status_rows
        ],
        "values": [
            row["total"] for row in status_rows
        ]
    }

    # =====================================
    # MATERIAL STOCK CHART
    # =====================================

    material_rows = models.Material.objects.order_by(
        "-quantity_on_hand"
    )[:6]

    material_chart = {
        "labels": [m.name for m in material_rows],
        "values": [
            float(m.quantity_on_hand)
            for m in material_rows
        ]
    }

    # =====================================
    # MONTHLY PRODUCTION TREND
    # =====================================

    monthly_rows = (
        models.WorkOrder.objects
        .filter(
            status="completed",
            completed_at__isnull=False
        )
        .annotate(month=TruncMonth("completed_at"))
        .values("month")
        .annotate(total=Sum("produced_quantity"))
        .order_by("month")
    )

    monthly_chart = {
        "labels": [
            row["month"].strftime("%b %Y")
            for row in monthly_rows
        ],
        "values": [
            row["total"]
            for row in monthly_rows
        ]
    }

    # =====================================
    # FINAL DASHBOARD CONTEXT
    # =====================================

    context = {
        "product_count": product_count,
        "material_count": material_count,
        "active_orders": active_orders,
        "completed_orders": completed_orders,
        "low_material_count": low_material_count,
        "low_materials": low_materials,
        "recent_orders": recent_orders,

        "production_efficiency": round(
            production_efficiency, 2
        ),

        "rejection_rate": round(
            rejection_rate, 2
        ),

        "rejected_quantity": rejected_quantity,
        "daily_output": daily_output,

        "inventory_value": inventory_value,

        "material_value": material_value,

        "finished_goods_value": finished_goods_value,

        "total_purchase_orders": total_purchase_orders,

        "pending_purchase_orders": pending_purchase_orders,

        "purchase_value": purchase_value,

        "total_production_cost": total_production_cost,

        "total_machines": total_machines,

        "available_machines": available_machines,

        "maintenance_machines": maintenance_machines,

        "production_target": production_target,
        "actual_production": actual_production,
        "remaining_production": remaining_production,
        "production_achievement": round(production_achievement, 2),

        "total_revenue": total_revenue,
        "total_operating_expenses": total_operating_expenses,
        "gross_profit": gross_profit,
        "net_profit": net_profit,
        "finance_chart": finance_chart,

        "status_chart": status_chart,

        "material_chart": material_chart,

        "monthly_chart": monthly_chart,
    }

    return render(
        request,
        "manufacturing/dashboard.html",
        context
    )

@login_required
def records(request, section):
    if section == "movements":
        _require_permission(request, "view_inventorytransaction")
        items = models.InventoryTransaction.objects.select_related("material","product","created_by").order_by("-created_at")
        columns = ["Date","Transaction","Material","Product","Quantity","Reference","By"]
        rows = [{"pk": x.pk, "cells": [
            timezone.localtime(x.created_at).strftime("%d %b %Y %H:%M"),
            x.get_transaction_type_display(), x.material.name if x.material else "—",
            x.product.name if x.product else "—", x.quantity, x.reference or "—",
            x.created_by.username if x.created_by else "System"
        ]} for x in items]
        return render(request,"manufacturing/records.html",{"title":"Stock Movements","section":section,"columns":columns,"rows":rows,"read_only":True})
    if section not in REGISTRY: return redirect("dashboard")
    title, model, form_class, fields = REGISTRY[section]
    _require_permission(request, f"view_{model._meta.model_name}")
    qs = model.objects.all().order_by("-created_at")
    rows = []
    for obj in qs:
        row = {"pk": obj.pk, "cells": [_display(obj, f) for f in fields],
               "status": getattr(obj, "status", "")}
        if isinstance(obj, models.WorkOrder):
            row["issued"] = obj.materials_issued
            row["planned"] = obj.planned_quantity
        if isinstance(obj, models.PurchaseOrder):
            row["balance"] = obj.balance_quantity
        rows.append(row)
    columns = [model._meta.get_field(f).verbose_name.title() for f in fields]
    return render(request,"manufacturing/records.html",{"title":title,"section":section,"columns":columns,"rows":rows,"read_only":False})

def _scanner_can_view(user):
    return (
        user.has_perm("manufacturing.view_material")
        or user.has_perm("manufacturing.view_product")
    )


@login_required
def barcode_scanner(request):
    if not _scanner_can_view(request.user):
        raise PermissionDenied("You do not have permission to view inventory.")

    can_adjust_materials = (
        request.user.has_perm("manufacturing.change_material")
        and request.user.has_perm("manufacturing.add_inventorytransaction")
    )
    can_adjust_products = (
        request.user.has_perm("manufacturing.change_product")
        and request.user.has_perm("manufacturing.add_inventorytransaction")
    )

    return render(
        request,
        "manufacturing/barcode_scanner.html",
        {
            "can_adjust_stock": can_adjust_materials or can_adjust_products,
            "can_add_product": request.user.has_perm(
                "manufacturing.add_product"
            ),
            "can_view_materials": request.user.has_perm(
                "manufacturing.view_material"
            ),
        },
    )


@login_required
def barcode_lookup(request):
    if request.method != "GET":
        return JsonResponse(
            {"error": "GET method required."},
            status=405,
        )

    if not _scanner_can_view(request.user):
        raise PermissionDenied(
            "You do not have permission to view inventory."
        )

    code = request.GET.get("code", "").strip()

    if not code:
        return JsonResponse(
            {"error": "Scan or enter a SKU/barcode first."},
            status=400,
        )

    matches = []

    if request.user.has_perm("manufacturing.view_material"):
        materials = models.Material.objects.filter(
            is_active=True
        ).filter(
            Q(sku__iexact=code) | Q(barcode__iexact=code)
        ).distinct()[:2]

        for material in materials:
            matches.append(("material", material))

    if request.user.has_perm("manufacturing.view_product"):
        products = models.Product.objects.filter(
            is_active=True
        ).filter(
            Q(sku__iexact=code) | Q(barcode__iexact=code)
        ).distinct()[:2]

        for product in products:
            matches.append(("product", product))

    if not matches:
        return JsonResponse(
            {
                "error": (
                    f"No active product or material matches “{code}”."
                )
            },
            status=404,
        )

    if len(matches) > 1:
        return JsonResponse(
            {
                "error": (
                    "This code matches more than one inventory item. "
                    "Check that each item has a different SKU/barcode."
                )
            },
            status=409,
        )

    kind, item = matches[0]

    if kind == "material":
        stock = item.quantity_on_hand
    else:
        stock = item.finished_stock

    can_adjust = (
        request.user.has_perm(f"manufacturing.change_{kind}")
        and request.user.has_perm(
            "manufacturing.add_inventorytransaction"
        )
    )

    return JsonResponse(
        {
            "id": item.pk,
            "kind": kind,
            "name": item.name,
            "sku": item.sku,
            "unit": item.unit,
            "stock": str(stock),
            "reorder_level": str(item.reorder_level),
            "can_adjust": can_adjust,
        }
    )

@login_required
@require_POST
@transaction.atomic
def barcode_stock_adjustment(request):
    if not _scanner_can_view(request.user):
        raise PermissionDenied("You do not have permission to view inventory.")

    kind = request.POST.get("kind", "").strip()
    item_id = request.POST.get("item_id", "").strip()
    direction = request.POST.get("direction", "").strip()

    if kind not in {"material", "product"}:
        return JsonResponse(
            {"error": "Choose a valid inventory item."},
            status=400,
        )

    if direction not in {"in", "out"}:
        return JsonResponse(
            {"error": "Choose a valid stock movement."},
            status=400,
        )

    if (
        not request.user.has_perm(f"manufacturing.change_{kind}")
        or not request.user.has_perm(
            "manufacturing.add_inventorytransaction"
        )
    ):
        raise PermissionDenied(
            "You do not have permission to adjust stock."
        )

    try:
        quantity = Decimal(request.POST.get("quantity", ""))
    except (InvalidOperation, TypeError, ValueError):
        return JsonResponse(
            {"error": "Enter a valid quantity."},
            status=400,
        )

    if not quantity.is_finite() or quantity <= 0:
        return JsonResponse(
            {"error": "Quantity must be greater than zero."},
            status=400,
        )

    if kind == "material":
        model = models.Material
    else:
        model = models.Product

    try:
        item = model.objects.select_for_update().get(
            pk=item_id,
            is_active=True,
        )
    except (model.DoesNotExist, ValueError, TypeError):
        return JsonResponse(
            {"error": "That active inventory item was not found."},
            status=404,
        )

    if kind == "material":
        stock_field = "quantity_on_hand"
    else:
        stock_field = "finished_stock"

    old_stock = getattr(item, stock_field)

    if direction == "in":
        new_stock = old_stock + quantity
    else:
        new_stock = old_stock - quantity

    if new_stock < 0:
        return JsonResponse(
            {
                "error": (
                    f"Not enough stock. Available: {old_stock} {item.unit}."
                )
            },
            status=400,
        )

    setattr(item, stock_field, new_stock)
    item.save(update_fields=[stock_field, "updated_at"])

    models.InventoryTransaction.objects.create(
        transaction_type=(
            "adjustment_in" if direction == "in" else "adjustment_out"
        ),
        material=item if kind == "material" else None,
        product=item if kind == "product" else None,
        quantity=quantity,
        reference=f"SCAN-{timezone.localdate():%Y%m%d}",
        note=(
            request.POST.get("note", "").strip()[:255]
            or f"Barcode scanner stock adjustment ({direction})"
        ),
        created_by=request.user,
    )

    return JsonResponse(
        {
            "ok": True,
            "stock": str(new_stock),
            "unit": item.unit,
        }
    )

@login_required
def record_create(request, section):
    if section not in REGISTRY: return redirect("dashboard")
    title, model, form_class, fields = REGISTRY[section]
    _require_permission(request, f"add_{model._meta.model_name}")
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if isinstance(obj, models.WorkOrder) and not obj.created_by_id: obj.created_by = request.user
        obj.save()
        messages.success(request, f"{title}: record created successfully.")
        return redirect("records", section=section)
    return render(request,"manufacturing/form.html",{"form":form,"title":f"Add {title}","section":section})

@login_required
def record_edit(request, section, pk):
    if section not in REGISTRY: return redirect("dashboard")
    title, model, form_class, fields = REGISTRY[section]
    _require_permission(request, f"change_{model._meta.model_name}")
    obj = get_object_or_404(model, pk=pk)
    form = form_class(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Record updated successfully.")
        return redirect("records", section=section)
    return render(request,"manufacturing/form.html",{"form":form,"title":f"Edit {title}","section":section})

@login_required
def record_delete(request, section, pk):
    if section not in REGISTRY: return redirect("dashboard")
    title, model, form_class, fields = REGISTRY[section]
    _require_permission(request, f"delete_{model._meta.model_name}")
    obj = get_object_or_404(model, pk=pk)
    if request.method == "POST":
        try:
            obj.delete()
            messages.success(request, "Record deleted.")
        except Exception:
            messages.error(request, "This record is linked to other records and cannot be deleted. Deactivate it or remove dependent records first.")
        return redirect("records", section=section)
    return render(request,"manufacturing/confirm_delete.html",{"obj":obj,"title":title,"section":section})

@login_required
@require_POST
@transaction.atomic
def receive_purchase_order(request, pk):

    _require_permission(
    request,
    "receive_purchaseorder"
)

    po = get_object_or_404(
        models.PurchaseOrder.objects.select_for_update(),
        pk=pk
    )

    # Only ordered or partially received orders
    if po.status not in ["ordered", "part_received"]:
        messages.error(
            request,
            "Only ordered or partially received purchase orders can receive stock."
        )
        return redirect("records", section="purchaseorders")

    # Validate received quantity
    try:
        qty = Decimal(request.POST.get("receive_quantity", ""))

    except (InvalidOperation, TypeError, ValueError):
        messages.error(
            request,
            "Enter a valid received quantity."
        )
        return redirect("records", section="purchaseorders")

    if not qty.is_finite() or qty <= 0:
        messages.error(
            request,
            "Received quantity must be greater than zero."
        )
        return redirect("records", section="purchaseorders")

    balance = po.balance_quantity

    if balance <= 0 or qty > balance:
        messages.error(
            request,
            f"Maximum receivable quantity is {balance}."
        )
        return redirect("records", section="purchaseorders")

    # Lock material stock before updating
    material = models.Material.objects.select_for_update().get(
        pk=po.material_id
    )

    old_qty = material.quantity_on_hand
    new_qty = old_qty + qty

    # Weighted average purchase cost
    if new_qty > 0:

        new_average_cost = (
            (old_qty * material.average_unit_cost)
            + (qty * po.unit_cost)
        ) / new_qty

        material.average_unit_cost = new_average_cost.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    material.quantity_on_hand = new_qty

    material.save(
        update_fields=[
            "quantity_on_hand",
            "average_unit_cost",
            "updated_at"
        ]
    )

    # Update Purchase Order
    po.received_quantity += qty

    if po.received_quantity >= po.quantity:
        po.status = "received"
    else:
        po.status = "part_received"

    po.save(
        update_fields=[
            "received_quantity",
            "status",
            "updated_at"
        ]
    )

    # Create Inventory Ledger Entry
    models.InventoryTransaction.objects.create(
        transaction_type="purchase_in",
        material=material,
        quantity=qty,
        reference=po.po_number,
        note="Purchase order receipt",
        created_by=request.user
    )

    messages.success(
        request,
        f"Successfully received {qty} {material.unit} of {material.name}."
    )

    return redirect("records", section="purchaseorders")


@login_required
@require_POST
@transaction.atomic
def issue_work_order(request, pk):

    _require_permission(
    request,
    "issue_workorder_materials"
)

    order = get_object_or_404(
        models.WorkOrder.objects.select_for_update(),
        pk=pk
    )

    # Prevent duplicate material issue
    if order.materials_issued:
        messages.info(
            request,
            "Materials have already been issued for this work order."
        )
        return redirect("records", section="workorders")

    # Only draft or released orders can issue materials
    if order.status not in ["draft", "released"]:
        messages.error(
            request,
            "This work order cannot issue materials in its current status."
        )
        return redirect("records", section="workorders")

    # Check existing inventory ledger entries
    existing_issue = models.InventoryTransaction.objects.filter(
        transaction_type="production_issue",
        reference=order.order_no
    ).exists()

    if existing_issue:
        messages.error(
            request,
            "An existing material issue transaction was found. "
            "Please review the inventory ledger."
        )
        return redirect("records", section="workorders")

    # Lock BOM records
    bom = list(
        models.BOMItem.objects.select_for_update()
        .filter(product_id=order.product_id)
        .order_by("material_id")
    )

    if not bom:
        messages.error(
            request,
            "This product has no BOM. Add BOM items first."
        )
        return redirect("records", section="workorders")

    # Lock all required materials in consistent order
    material_ids = sorted({item.material_id for item in bom})

    locked_materials = {
        material.pk: material
        for material in models.Material.objects.select_for_update()
        .filter(pk__in=material_ids)
        .order_by("pk")
    }

    requirements = []

    # Validate every material before deducting any stock
    for item in bom:

        material = locked_materials[item.material_id]

        if not material.is_active:
            messages.error(
                request,
                f"{material.name} is inactive and cannot be issued."
            )
            return redirect("records", section="workorders")

        if item.quantity_per_unit <= 0 or item.wastage_percent < 0:
            messages.error(
                request,
                f"Invalid BOM quantity for {material.name}."
            )
            return redirect("records", section="workorders")

        raw_needed = (
            item.quantity_per_unit
            * Decimal(order.planned_quantity)
            * (
                Decimal("1")
                + item.wastage_percent / Decimal("100")
            )
        )

        # Material stock supports 3 decimal places.
        # Round upward to avoid issuing less than required.
        needed = raw_needed.quantize(
            Decimal("0.001"),
            rounding=ROUND_CEILING
        )

        if material.quantity_on_hand < needed:
            messages.error(
                request,
                f"Insufficient {material.name}. "
                f"Required: {needed}, "
                f"Available: {material.quantity_on_hand}."
            )
            return redirect("records", section="workorders")

        requirements.append(
            (material, needed)
        )

    # All materials validated. Now deduct stock.
    material_cost = Decimal("0.00")

    for material, needed in requirements:

        material.quantity_on_hand -= needed

        material.save(
            update_fields=[
                "quantity_on_hand",
                "updated_at"
            ]
        )

        material_cost += (
            needed * material.average_unit_cost
        )

        # Inventory ledger
        models.InventoryTransaction.objects.create(
            transaction_type="production_issue",
            material=material,
            quantity=needed,
            reference=order.order_no,
            note="Issued against work order",
            created_by=request.user
        )

    # Update work order
    order.materials_issued = True
    order.issued_at = timezone.now()
    order.status = "in_progress"

    order.save(
        update_fields=[
            "materials_issued",
            "issued_at",
            "status",
            "updated_at"
        ]
    )

    # Update production cost
    cost, created = models.ProductionCost.objects.get_or_create(
        work_order=order
    )

    cost.material_cost = material_cost.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    cost.save(
        update_fields=[
            "material_cost",
            "updated_at"
        ]
    )

    messages.success(
        request,
        "BOM materials issued successfully. "
        "Raw material stock and production cost updated."
    )

    return redirect("records", section="workorders")




@login_required
@require_POST
@transaction.atomic
def complete_work_order(request, pk):

    _require_permission(
        request,
        "complete_workorder_production"
    )

    order = get_object_or_404(
        models.WorkOrder.objects.select_for_update(),
        pk=pk
    )


    # Check production status
    if order.status != "in_progress":
        messages.error(
            request,
            "This work order is not currently in production."
        )
        return redirect("records", section="workorders")

    # Check raw materials issue
    if not order.materials_issued:
        messages.error(
            request,
            "Raw materials must be issued before production completion."
        )
        return redirect("records", section="workorders")

    # Get produced quantity
    try:
        produced_quantity = int(
            request.POST.get("produced_quantity", "")
        )
    except (TypeError, ValueError):
        messages.error(
            request,
            "Please enter a valid produced quantity."
        )
        return redirect("records", section="workorders")

    # Validate quantity
    if produced_quantity < 1:
        messages.error(
            request,
            "Produced quantity must be at least 1."
        )
        return redirect("records", section="workorders")

    if produced_quantity > order.planned_quantity:
        messages.error(
            request,
            "Produced quantity cannot exceed planned quantity."
        )
        return redirect("records", section="workorders")

    # Send production to quality control
    order.produced_quantity = produced_quantity
    order.status = "qc_pending"

    order.save(
        update_fields=[
            "produced_quantity",
            "status",
            "updated_at"
        ]
    )

    messages.success(
        request,
        f"Production completed: {produced_quantity} units sent to Quality Control."
    )

    return redirect("records", section="workorders")



@login_required
@require_POST
@transaction.atomic
def finalize_quality(request, pk):

    _require_permission(
        request,
        "finalize_workorder_quality"
    )

    order = get_object_or_404(
        models.WorkOrder.objects.select_for_update().select_related("product"),
        pk=pk
    )

    inspection = order.inspections.order_by("-created_at").first()
    if order.status != "qc_pending" or not inspection:
        messages.error(request,"This work order needs a production completion and a quality inspection first.")
        return redirect("records",section="workorders")
    if inspection.inspected_quantity != order.produced_quantity:
        messages.error(request,"Inspection quantity must exactly match the produced quantity.")
        return redirect("records",section="workorders")
    if inspection.accepted_quantity + inspection.rejected_quantity != inspection.inspected_quantity:
        messages.error(request,"Accepted + rejected quantities must equal inspected quantity.")
        return redirect("records",section="workorders")
    if inspection.accepted_quantity > order.produced_quantity:
        messages.error(request,"Accepted quantity cannot exceed the produced quantity.")
        return redirect("records",section="workorders")
    if inspection.result not in ["passed","conditional"] or inspection.accepted_quantity <= 0:
        messages.error(request,"Quality inspection must pass or be conditional with accepted units.")
        return redirect("records",section="workorders")
    order.accepted_quantity = inspection.accepted_quantity
    order.rejected_quantity = inspection.rejected_quantity
    order.product.finished_stock += inspection.accepted_quantity
    order.product.save()
    models.InventoryTransaction.objects.create(transaction_type="finished_in",product=order.product,quantity=inspection.accepted_quantity,reference=order.order_no,note="QC accepted finished goods",created_by=request.user)
    order.status = "completed"
    order.completed_at = timezone.now()
    order.save()
    messages.success(request,f"Work order finalized. {inspection.accepted_quantity} accepted units added to finished stock.")
    return redirect("records",section="workorders")

@login_required
def reports(request):
    _require_permission(request, "view_manufacturing_reports", ("view_productioncost",))
    total_material_value = sum((m.quantity_on_hand*m.average_unit_cost for m in models.Material.objects.all()), Decimal("0"))
    total_finished_value = sum((p.finished_stock*p.selling_price for p in models.Product.objects.all()), Decimal("0"))
    costs = models.ProductionCost.objects.select_related("work_order","work_order__product").order_by("-updated_at")[:10]
    return render(request,"manufacturing/reports.html",{
        "total_material_value":total_material_value,"total_finished_value":total_finished_value,
        "completed_count":models.WorkOrder.objects.filter(status="completed").count(),
        "open_count":models.WorkOrder.objects.exclude(status__in=["completed","cancelled"]).count(),
        "low_count":models.Material.objects.filter(quantity_on_hand__lte=F("reorder_level")).count(),
        "costs":costs,
    })

@login_required
def export_report(request):
    _require_permission(request, "view_manufacturing_reports", ("view_productioncost",))
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="NIRMANIX-production-report.csv"'
    writer = csv.writer(response)
    writer.writerow(["Work Order","Product","Planned","Produced","Accepted","Rejected","Status","Due Date"])
    for o in models.WorkOrder.objects.select_related("product").order_by("order_no"):
        writer.writerow([o.order_no,o.product.name,o.planned_quantity,o.produced_quantity,o.accepted_quantity,o.rejected_quantity,o.get_status_display(),o.due_date])
    return response
