
from decimal import Decimal

from django.db.models import F, Sum, Count
from django.utils import timezone

from manufacturing.models import (
    Material,
    Product,
    WorkOrder,
    PurchaseOrder,
    ProductionCost,
    QualityInspection,
    Machine,
    MachineMaintenance,
    Sale,
    OperatingExpense,
)


def build_erp_context():
    """Read-only summary of current ERP information."""

    today = timezone.localdate()

    low_stock = (
        Material.objects
        .filter(
            is_active=True,
            quantity_on_hand__lte=F("reorder_level")
        )
        .select_related("supplier")
        .order_by("quantity_on_hand")
    )

    active_orders = (
        WorkOrder.objects
        .exclude(status__in=["completed", "cancelled"])
        .select_related("product", "machine")
        .order_by("due_date")
    )

    pending_orders = (
        PurchaseOrder.objects
        .filter(status__in=["ordered", "part_received"])
        .select_related("supplier", "material")
        .order_by("expected_date")
    )

    pending_quality = (
        QualityInspection.objects
        .filter(result="pending")
        .select_related("work_order", "work_order__product")
    )

    total_production_cost = sum(
        (item.total_cost for item in ProductionCost.objects.all()),
        Decimal("0.00")
    )

    total_revenue = sum(
        (
            sale.total_amount
            for sale in Sale.objects.filter(status="confirmed")
        ),
        Decimal("0.00")
    )

    total_expenses = (
        OperatingExpense.objects.aggregate(
            total=Sum("amount")
        )["total"] or Decimal("0.00")
    )

    material_value = sum(
        (
            item.quantity_on_hand * item.average_unit_cost
            for item in Material.objects.all()
        ),
        Decimal("0.00")
    )

    finished_goods_value = sum(
        (
            item.finished_stock * item.selling_price
            for item in Product.objects.all()
        ),
        Decimal("0.00")
    )

    return {
        "generated_on": today.isoformat(),

        "summary": {
            "total_products": Product.objects.count(),
            "total_materials": Material.objects.count(),
            "total_machines": Machine.objects.count(),
            "available_machines": Machine.objects.filter(status="available").count(),

"machines_under_maintenance": Machine.objects.filter(status="maintenance").count(),

"inactive_machines": Machine.objects.filter(status="inactive").count(),
            "active_work_orders": active_orders.count(),
            "low_stock_items": low_stock.count(),
            "pending_purchase_orders": pending_orders.count(),
            "pending_quality_inspections": pending_quality.count(),
            "total_production_cost": str(total_production_cost),
            "total_sales_revenue": str(total_revenue),
            "operating_expenses": str(total_expenses),
            "raw_material_value": str(material_value),
            "finished_goods_value": str(finished_goods_value),
        },

        "work_order_status": list(
            WorkOrder.objects
            .values("status")
            .annotate(total=Count("id"))
            .order_by("status")
        ),

        "low_stock_materials": [
            {
                "sku": item.sku,
                "name": item.name,
                "quantity": str(item.quantity_on_hand),
                "unit": item.unit,
                "reorder_level": str(item.reorder_level),
                "supplier": (
                    item.supplier.name if item.supplier else "Not assigned"
                ),
            }
            for item in low_stock[:10]
        ],

        "active_work_orders": [
            {
                "order_no": item.order_no,
                "product": item.product.name,
                "planned_quantity": item.planned_quantity,
                "produced_quantity": item.produced_quantity,
                "due_date": item.due_date.isoformat(),
                "status": item.get_status_display(),
                "machine": (
                    item.machine.name if item.machine else "Not assigned"
                ),
            }
            for item in active_orders[:10]
        ],

        "pending_purchase_orders": [
            {
                "po_number": item.po_number,
                "supplier": item.supplier.name,
                "material": item.material.name,
                "quantity": str(item.quantity),
                "received_quantity": str(item.received_quantity),
                "status": item.get_status_display(),
            }
            for item in pending_orders[:10]
        ],

        "pending_quality_inspections": [
            {
                "work_order": item.work_order.order_no,
                "product": item.work_order.product.name,
                "inspected_quantity": item.inspected_quantity,
                "inspection_date": item.inspection_date.isoformat(),
            }
            for item in pending_quality[:10]
        ],

        "machine_status": list(
            Machine.objects
            .values("status")
            .annotate(total=Count("id"))
            .order_by("status")
        ),

        "pending_maintenance": [
            {
                "machine": item.machine.name,
                "type": item.maintenance_type,
                "scheduled_date": item.scheduled_date.isoformat(),
                "status": item.get_status_display(),
            }
            for item in (
                MachineMaintenance.objects
                .exclude(status="completed")
                .select_related("machine")
                .order_by("scheduled_date")[:10]
            )
        ],
    }


def ask_nirmanix_ai(question):
    """
    Free, rule-based NIRMANIX ERP assistant.
    Uses live database information without external AI APIs.
    """

    question = (question or "").strip()
    q = question.lower()

    if not question:
        return "Please enter a question in English."

    try:
        data = build_erp_context()
        summary = data["summary"]

        def show_records(records, fields):
            if not records:
                return "No matching records found."

            lines = []

            for record in records:
                details = [
                    f"{label}: {record.get(key, 'N/A')}"
                    for key, label in fields
                ]
                lines.append("- " + " | ".join(details))

            return "\n".join(lines)

        # Greetings
        if q in ["hi", "hello", "hey", "good morning",
                 "good afternoon", "good evening"]:
            return (
                "Hello! I am NIRMANIX Smart Assistant. "
                "I can help you understand your manufacturing "
                "ERP data. What would you like to know?"
            )

        # Help
        if any(word in q for word in [
            "help", "what can you do", "available questions"
        ]):
            return (
                "I can help you with:\n"
                "1. Product and material information\n"
                "2. Low stock and inventory\n"
                "3. Work orders and production status\n"
                "4. Purchase orders and suppliers\n"
                "5. Production costs and sales revenue\n"
                "6. Quality inspections\n"
                "7. Machine status and maintenance\n"
                "8. ERP summary and financial information\n"
            )

        # Low stock
        if any(word in q for word in [
    "low stock",
    "low in stock",
    "low on stock",
    "stock shortage",
    "reorder",
    "shortage",
    "below stock",
    "কম স্টক",
    "স্টক কম",
    "মজুদ কম",
    "কাঁচামাল কম"
]):
            records = data["low_stock_materials"]

            if not records:
                return "There are currently no low-stock materials."

            return (
                f"Low Stock Items: {summary['low_stock_items']}\n\n"
                + show_records(
                    records,
                    [
                        ("name", "Material"),
                        ("sku", "SKU"),
                        ("quantity", "Available Quantity"),
                        ("unit", "Unit"),
                        ("reorder_level", "Reorder Level"),
                        ("supplier", "Supplier"),
                    ]
                )
            )

        # Pending purchase orders
        if "purchase order" in q or "purchase orders" in q:
            records = data["pending_purchase_orders"]

            return (
                f"Pending Purchase Orders: "
                f"{summary['pending_purchase_orders']}\n\n"
                + show_records(
                    records,
                    [
                        ("po_number", "PO Number"),
                        ("supplier", "Supplier"),
                        ("material", "Material"),
                        ("quantity", "Quantity"),
                        ("received_quantity", "Received"),
                        ("status", "Status"),
                    ]
                )
            )

        # Quality inspections
        if "quality" in q or "inspection" in q:
            records = data["pending_quality_inspections"]

            return (
                f"Pending Quality Inspections: "
                f"{summary['pending_quality_inspections']}\n\n"
                + show_records(
                    records,
                    [
                        ("work_order", "Work Order"),
                        ("product", "Product"),
                        ("inspected_quantity", "Inspected Quantity"),
                        ("inspection_date", "Date"),
                    ]
                )
            )

                # Machine Status
        if "machine" in q and any(word in q for word in [
            "available",
            "under maintenance",
            "inactive",
            "status",
            "how many machines",
        ]):
            return (
                f"Total Machines: {summary['total_machines']}\n"
                f"Available Machines: {summary['available_machines']}\n"
                f"Under Maintenance: {summary['machines_under_maintenance']}\n"
                f"Inactive Machines: {summary['inactive_machines']}"
            )

        # Machine maintenance
        if "maintenance" in q:
            records = data["pending_maintenance"]

            return (
                f"Pending Machine Maintenance: "
                f"{len(records)} records listed.\n\n"
                + show_records(
                    records,
                    [
                        ("machine", "Machine"),
                        ("type", "Maintenance Type"),
                        ("scheduled_date", "Scheduled Date"),
                        ("status", "Status"),
                    ]
                )
            )

        # Work orders
        if "work order" in q or "work orders" in q:
            records = data["active_work_orders"]

            return (
                f"Active Work Orders: "
                f"{summary['active_work_orders']}\n\n"
                + show_records(
                    records,
                    [
                        ("order_no", "Order Number"),
                        ("product", "Product"),
                        ("planned_quantity", "Planned Quantity"),
                        ("produced_quantity", "Produced Quantity"),
                        ("due_date", "Due Date"),
                        ("status", "Status"),
                        ("machine", "Machine"),
                    ]
                )
            )

        # Production cost
        if "production cost" in q or "manufacturing cost" in q:
            return (
                "Total Production Cost: "
                + summary["total_production_cost"]
            )

        # Sales revenue
        if "revenue" in q or "sales" in q:
            return (
                "Total Confirmed Sales Revenue: "
                + summary["total_sales_revenue"]
            )

        # Operating expenses
        if "expense" in q or "expenses" in q:
            return (
                "Total Operating Expenses: "
                + summary["operating_expenses"]
            )

        # Finished goods value
        if "finished goods" in q:
            return (
                "Finished Goods Inventory Value: "
                + summary["finished_goods_value"]
            )

        # Raw material value
        if "material value" in q or "raw material value" in q:
            return (
                "Raw Material Inventory Value: "
                + summary["raw_material_value"]
            )

        # Products
        if "product" in q:
            return (
                "Total Registered Products: "
                + str(summary["total_products"])
            )

        # Materials
        if "material" in q:
            return (
                "Total Registered Materials: "
                + str(summary["total_materials"])
            )

        # Machines
        if "machine" in q:
            statuses = data["machine_status"]

            return (
                f"Total Registered Machines: "
                f"{summary['total_machines']}\n\n"
                "Machine Status:\n"
                + show_records(
                    statuses,
                    [
                        ("status", "Status"),
                        ("total", "Count"),
                    ]
                )
            )

        # Production overview
        if "production" in q:
            return (
                f"Active Work Orders: "
                f"{summary['active_work_orders']}\n"
                f"Total Production Cost: "
                f"{summary['total_production_cost']}\n"
                "For individual work order details, "
                "ask about work orders."
            )

        # Dashboard summary
        if "summary" in q or "overview" in q or "dashboard" in q:
            return (
                "NIRMANIX ERP Summary\n\n"
                f"Products: {summary['total_products']}\n"
                f"Materials: {summary['total_materials']}\n"
                f"Machines: {summary['total_machines']}\n"
                f"Active Work Orders: "
                f"{summary['active_work_orders']}\n"
                f"Low Stock Items: {summary['low_stock_items']}\n"
                f"Pending Purchase Orders: "
                f"{summary['pending_purchase_orders']}\n"
                f"Pending Quality Inspections: "
                f"{summary['pending_quality_inspections']}\n"
                f"Production Cost: "
                f"{summary['total_production_cost']}\n"
                f"Sales Revenue: "
                f"{summary['total_sales_revenue']}"
            )

        return (
            "I could not identify this question.\n\n"
            "I can answer questions about products, materials, "
            "inventory, work orders, production, purchase orders, "
            "quality inspections, machines, maintenance and costs.\n\n"
            "Please try asking in a different way."
        )

    except Exception as error:
        return (
            "NIRMANIX Assistant Error: "
            f"{type(error).__name__}: {error}"
        )
