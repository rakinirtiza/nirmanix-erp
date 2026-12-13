
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


# -----------------------------------------
# ERP SECTION AND DATABASE MODEL MAPPING
# -----------------------------------------

SECTION_MODELS = {

    # Master Data
    "products": "product",
    "materials": "material",
    "bom": "bomitem",
    "suppliers": "supplier",
    "machines": "machine",

    # Production
    "plans": "productionplan",
    "workorders": "workorder",
    "quality": "qualityinspection",
    "costs": "productioncost",

    # Procurement and Assets
    "purchaseorders": "purchaseorder",
    "maintenance": "machinemaintenance",

    # Inventory
    "movements": "inventorytransaction",

    # Finance
    "sales": "sale",
    "expenses": "operatingexpense",
}


VALID_ACTIONS = {
    "view",
    "add",
    "change",
    "delete",
}


# -----------------------------------------
# CHECK SECTION PERMISSIONS
# -----------------------------------------

def can_access_section(user, section, action="view"):

    # User must be logged in and active
    if not user.is_authenticated or not user.is_active:
        return False

    # Reject unknown actions
    if action not in VALID_ACTIONS:
        return False

    # Find the model for this section
    model_name = SECTION_MODELS.get(section)

    if model_name is None:
        return False

    # Build Django permission name
    permission_name = (
        f"manufacturing.{action}_{model_name}"
    )

    # Django checks user and group permissions
    return user.has_perm(permission_name)


# -----------------------------------------
# PROTECT A MANUFACTURING VIEW
# -----------------------------------------

def section_permission_required(action="view"):

    if action not in VALID_ACTIONS:
        raise ValueError("Invalid permission action.")

    def decorator(view_func):

        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):

            section = kwargs.get("section")

            # Fail closed if no section is supplied
            if not section:
                raise PermissionDenied(
                    "Manufacturing section not specified."
                )

            if not can_access_section(
                request.user,
                section,
                action
            ):
                raise PermissionDenied(
                    "You do not have permission "
                    "to perform this operation."
                )

            return view_func(
                request,
                *args,
                **kwargs
            )

        return wrapper

    return decorator
