
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError


ALL_MODELS = (
    "supplier",
    "material",
    "product",
    "bomitem",
    "machine",
    "productionplan",
    "workorder",
    "qualityinspection",
    "purchaseorder",
    "inventorytransaction",
    "productioncost",
    "machinemaintenance",
    "sale",
    "operatingexpense",
)


def make_permissions(
    view=(),
    add=(),
    change=(),
    delete=(),
    custom=(),
):
    result = set(custom)

    for action, models in (
        ("view", view),
        ("add", add),
        ("change", change),
        ("delete", delete),
    ):
        result.update(
            f"{action}_{model}" for model in models
        )

    return result


ROLE_PERMISSIONS = {
    "Operations Manager": make_permissions(
        view=ALL_MODELS,
        add=ALL_MODELS,
        change=ALL_MODELS,
        delete=(
            "supplier", "bomitem", "machine",
            "productionplan", "workorder",
            "qualityinspection", "purchaseorder",
            "productioncost", "machinemaintenance",
        ),
        custom=(
            "view_manufacturing_dashboard",
            "view_manufacturing_reports",
            "view_financial_dashboard",
            "issue_workorder_materials",
            "complete_workorder_production",
            "finalize_workorder_quality",
            "receive_purchaseorder",
        ),
    ),

    "Production Manager": make_permissions(
        view=(
            "supplier", "material", "product", "bomitem",
            "machine", "productionplan", "workorder",
            "qualityinspection", "purchaseorder",
            "inventorytransaction", "productioncost",
            "machinemaintenance",
        ),
        add=(
            "productionplan", "workorder",
            "bomitem", "qualityinspection",
            "productioncost",
        ),
        change=(
            "productionplan", "workorder",
            "bomitem", "qualityinspection",
            "productioncost",
        ),
        custom=(
            "view_manufacturing_dashboard",
            "view_manufacturing_reports",
            "issue_workorder_materials",
            "complete_workorder_production",
        ),
    ),

    "Production Operator": make_permissions(
        view=(
            "product", "material", "bomitem",
            "machine", "productionplan",
            "workorder", "inventorytransaction",
        ),
        custom=(
            "view_manufacturing_dashboard",
            "issue_workorder_materials",
            "complete_workorder_production",
        ),
    ),

    "Inventory Manager": make_permissions(
        view=(
            "supplier", "material", "product",
            "bomitem", "purchaseorder",
            "inventorytransaction",
        ),
        add=("supplier", "material", "purchaseorder"),
        change=("supplier", "material", "purchaseorder"),
        custom=(
            "view_manufacturing_dashboard",
            "receive_purchaseorder",
        ),
    ),

    "Procurement Officer": make_permissions(
        view=("supplier", "material", "purchaseorder"),
        add=("supplier", "purchaseorder"),
        change=("supplier", "purchaseorder"),
        custom=("view_manufacturing_dashboard",),
    ),

    "QC Inspector": make_permissions(
        view=(
            "product", "workorder",
            "qualityinspection", "inventorytransaction",
        ),
        add=("qualityinspection",),
        change=("qualityinspection",),
        custom=(
            "view_manufacturing_dashboard",
            "finalize_workorder_quality",
        ),
    ),

    "Maintenance Technician": make_permissions(
        view=("machine", "machinemaintenance", "workorder"),
        add=("machinemaintenance",),
        change=("machinemaintenance",),
        custom=("view_manufacturing_dashboard",),
    ),

    "Finance Manager": make_permissions(
        view=(
            "sale", "operatingexpense", "productioncost",
            "product", "workorder", "purchaseorder",
            "material",
        ),
        custom=(
            "view_manufacturing_dashboard",
            "view_manufacturing_reports",
            "view_financial_dashboard",
        ),
    ),

    "Viewer": make_permissions(
        view=ALL_MODELS,
        custom=("view_manufacturing_dashboard",),
    ),
}


class Command(BaseCommand):
    help = "Create NIRMANIX ERP role groups and permissions."

    def handle(self, *args, **options):

        permission_map = {
            permission.codename: permission
            for permission in Permission.objects.filter(
                content_type__app_label="manufacturing"
            )
        }

        # Administrator receives every manufacturing permission.
        administrator, _ = Group.objects.get_or_create(
            name="ERP Administrator"
        )
        administrator.permissions.set(permission_map.values())

        created_count = 0

        for role_name, codenames in ROLE_PERMISSIONS.items():

            missing = codenames - permission_map.keys()

            if missing:
                raise CommandError(
                    f"Missing permissions for {role_name}: "
                    f"{', '.join(sorted(missing))}. "
                    "Run migrations first."
                )

            group, created = Group.objects.get_or_create(
                name=role_name
            )

            group.permissions.set(
                permission_map[name] for name in sorted(codenames)
            )

            created_count += int(created)

            self.stdout.write(
                self.style.SUCCESS(
                    f"Configured role: {role_name}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Role setup completed. "
                f"{created_count} new groups created."
            )
        )
