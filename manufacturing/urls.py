from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    path("section/<str:section>/", views.records, name="records"),
    path("section/<str:section>/add/", views.record_create, name="record_create"),
    path(
        "section/<str:section>/<int:pk>/edit/",
        views.record_edit,
        name="record_edit",
    ),
    path(
        "section/<str:section>/<int:pk>/delete/",
        views.record_delete,
        name="record_delete",
    ),

    # Barcode & QR Scanner
    path("scanner/", views.barcode_scanner, name="barcode_scanner"),
    path("scanner/lookup/", views.barcode_lookup, name="barcode_lookup"),
    path(
        "scanner/adjust-stock/",
        views.barcode_stock_adjustment,
        name="barcode_stock_adjustment",
    ),

    path(
        "purchase-orders/<int:pk>/receive/",
        views.receive_purchase_order,
        name="receive_purchase_order",
    ),
    path("work-orders/<int:pk>/issue/", views.issue_work_order, name="issue_work_order"),
    path(
        "work-orders/<int:pk>/complete/",
        views.complete_work_order,
        name="complete_work_order",
    ),
    path(
        "work-orders/<int:pk>/finalize-quality/",
        views.finalize_quality,
        name="finalize_quality",
    ),

    path("reports/", views.reports, name="reports"),
    path("reports/export.csv", views.export_report, name="export_report"),
]