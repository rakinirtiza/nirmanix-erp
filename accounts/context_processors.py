
ADMIN_GROUP_NAME = "ERP Administrator"


def erp_user_context(request):

    user = request.user

    is_erp_admin = bool(
        user.is_authenticated
        and (
            user.is_superuser
            or user.groups.filter(
                name=ADMIN_GROUP_NAME
            ).exists()
        )
    )

    return {
        "is_erp_admin": is_erp_admin
    }
