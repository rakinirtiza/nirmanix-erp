
from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)
from django.views.decorators.http import require_POST
from .forms import (
    EmployeeCreateForm,
    EmployeeUpdateForm,
    PublicSignupForm,
    RoleForm,
    SignupApprovalForm,
)

User = get_user_model()

ADMIN_GROUP_NAME = "ERP Administrator"

def pending_signup_users():
    return (
        User.objects
        .filter(
            is_active=False,
            is_superuser=False,
            groups__isnull=True,
        )
        .distinct()
        .order_by("date_joined", "username")
    )


def signup_assignable_roles(user):
    return allowed_roles(user).exclude(name=ADMIN_GROUP_NAME)


def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = PublicSignupForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Your account request has been submitted. "
            "You can sign in after an administrator approves it.",
        )
        return redirect("login")

    return render(
        request,
        "registration/signup.html",
        {"form": form},
    )


# ---------------------------------
# ADMIN PERMISSION CHECK
# ---------------------------------

def is_erp_admin(user):

    return (
        user.is_authenticated
        and (
            user.is_superuser
            or user.groups.filter(
                name=ADMIN_GROUP_NAME
            ).exists()
        )
    )


def erp_admin_required(view_func):

    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        if not is_erp_admin(request.user):

            raise PermissionDenied(
                "You do not have permission to access this page."
            )

        return view_func(request, *args, **kwargs)

    return wrapper


def allowed_roles(user):

    roles = Group.objects.all().order_by("name")

    if not user.is_superuser:

        roles = roles.exclude(
            name=ADMIN_GROUP_NAME
        )

    return roles


# ---------------------------------
# EMPLOYEE LIST
# ---------------------------------

@erp_admin_required
def employee_list(request):

    employees = (
        User.objects
        .prefetch_related("groups")
        .order_by("username")
    )

    if not request.user.is_superuser:

        employees = employees.filter(
            is_superuser=False
        )

    return render(
        request,
        "accounts/employee_list.html",
        {
           "employees": employees,
"pending_signup_count": pending_signup_users().count(),
        }
    )
@erp_admin_required
def pending_approvals(request):
    roles = signup_assignable_roles(request.user)

    return render(
        request,
        "accounts/pending_approvals.html",
        {
            "pending_users": pending_signup_users(),
            "roles": roles,
        },
    )


@erp_admin_required
@require_POST
def approve_signup(request, pk):
    employee = get_object_or_404(
        pending_signup_users(),
        pk=pk,
    )

    form = SignupApprovalForm(
        request.POST,
        available_roles=signup_assignable_roles(request.user),
    )

    if not form.is_valid():
        messages.error(
            request,
            "Choose a valid role before approving this account.",
        )
        return redirect("accounts:pending_approvals")

    role = form.cleaned_data["role"]

    with transaction.atomic():
        employee.groups.set([role])
        employee.is_active = True
        employee.save(update_fields=["is_active"])

    messages.success(
        request,
        f"Account '{employee.username}' approved and assigned "
        f"the {role.name} role.",
    )
    return redirect("accounts:pending_approvals")

# ---------------------------------
# CREATE EMPLOYEE
# ---------------------------------

@erp_admin_required
def employee_create(request):

    form = EmployeeCreateForm(
        request.POST or None,
        allowed_roles=allowed_roles(request.user)
    )

    if request.method == "POST" and form.is_valid():

        employee = form.save()

        messages.success(
            request,
            f"Employee '{employee.username}' created successfully."
        )

        return redirect(
            "accounts:employee_list"
        )

    return render(
        request,
        "accounts/employee_form.html",
        {
            "form": form,
            "page_title": "Create Employee Account",
            "submit_label": "Create Employee"
        }
    )


# ---------------------------------
# EDIT EMPLOYEE
# ---------------------------------

@erp_admin_required
def employee_edit(request, pk):

    employee = get_object_or_404(
        User,
        pk=pk
    )

    if employee.is_superuser and not request.user.is_superuser:

        raise PermissionDenied(
            "Only superusers can edit superuser accounts."
        )

    if (
        not request.user.is_superuser
        and employee.pk != request.user.pk
        and employee.groups.filter(
            name=ADMIN_GROUP_NAME
        ).exists()
    ):

        raise PermissionDenied(
            "You cannot edit another ERP Administrator."
        )

    form = EmployeeUpdateForm(
        request.POST or None,
        instance=employee,
        allowed_roles=allowed_roles(request.user)
    )

    if employee.pk == request.user.pk:

        form.fields["role"].queryset = (
            employee.groups.all()
        )

        form.fields["role"].disabled = True
        form.fields["is_active"].disabled = True

    if request.method == "POST" and form.is_valid():

        form.save()

        messages.success(
            request,
            "Employee details updated successfully."
        )

        return redirect(
            "accounts:employee_list"
        )

    return render(
        request,
        "accounts/employee_form.html",
        {
            "form": form,
            "employee": employee,
            "page_title": "Edit Employee",
            "submit_label": "Save Changes"
        }
    )


# ---------------------------------
# ACTIVATE / DEACTIVATE EMPLOYEE
# ---------------------------------

@erp_admin_required
@require_POST
def employee_toggle_active(request, pk):

    employee = get_object_or_404(
        User,
        pk=pk
    )

    if employee.pk == request.user.pk:

        raise PermissionDenied(
            "You cannot deactivate your own account."
        )

    if employee.is_superuser:

    

        raise PermissionDenied(
            "Superuser accounts cannot be changed here."
        )
    if not employee.is_active and not employee.groups.exists():
        messages.error(
            request,
            "Assign a role and approve this signup from Pending Approvals.",
        )
        return redirect("accounts:employee_list")

    if (
        not request.user.is_superuser
        and employee.groups.filter(
            name=ADMIN_GROUP_NAME
        ).exists()
    ):

        raise PermissionDenied(
            "Only superusers can change Administrator status."
        )

    employee.is_active = not employee.is_active

    employee.save(
        update_fields=["is_active"]
    )

    messages.success(
        request,
        "Employee account status updated."
    )

    return redirect(
        "accounts:employee_list"
    )


# ---------------------------------
# RESET EMPLOYEE PASSWORD
# ---------------------------------

@erp_admin_required
def employee_reset_password(request, pk):

    employee = get_object_or_404(
        User,
        pk=pk
    )

    if employee.pk == request.user.pk:

        raise PermissionDenied(
            "Use Change Password for your own account."
        )

    if employee.is_superuser and not request.user.is_superuser:

        raise PermissionDenied(
            "You cannot reset a superuser password."
        )

    if (
        not request.user.is_superuser
        and employee.groups.filter(
            name=ADMIN_GROUP_NAME
        ).exists()
    ):

        raise PermissionDenied(
            "Only superusers can reset Administrator passwords."
        )

    form = SetPasswordForm(
        employee,
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        form.save()

        messages.success(
            request,
            "Employee password reset successfully."
        )

        return redirect(
            "accounts:employee_list"
        )

    return render(
        request,
        "accounts/password_form.html",
        {
            "form": form,
            "employee": employee
        }
    )


# ---------------------------------
# ROLE LIST
# ---------------------------------

@erp_admin_required
def role_list(request):

    roles = Group.objects.all().order_by("name")

    if not request.user.is_superuser:

        roles = roles.exclude(
            name=ADMIN_GROUP_NAME
        )

    role_rows = []

    for role in roles:

        role_rows.append({
            "group": role,
            "member_count": User.objects.filter(
                groups=role
            ).count(),
            "permission_count": role.permissions.count()
        })

    return render(
        request,
        "accounts/role_list.html",
        {
            "roles": role_rows
        }
    )


# ---------------------------------
# CREATE ROLE
# ---------------------------------

@erp_admin_required
def role_create(request):

    form = RoleForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        role_name = form.cleaned_data["name"]

        if (
            not request.user.is_superuser
            and role_name == ADMIN_GROUP_NAME
        ):

            form.add_error(
                "name",
                "Only superusers can create this role."
            )

        else:

            role = form.save()

            messages.success(
                request,
                f"Role '{role.name}' created successfully."
            )

            return redirect(
                "accounts:role_list"
            )

    return render(
        request,
        "accounts/role_form.html",
        {
            "form": form,
            "page_title": "Create Role",
            "submit_label": "Create Role"
        }
    )


# ---------------------------------
# EDIT ROLE AND PERMISSIONS
# ---------------------------------

@erp_admin_required
def role_edit(request, pk):

    role = get_object_or_404(
        Group,
        pk=pk
    )

    if (
        not request.user.is_superuser
        and role.name == ADMIN_GROUP_NAME
    ):

        raise PermissionDenied(
            "Only superusers can edit this role."
        )

    form = RoleForm(
        request.POST or None,
        instance=role
    )

    if request.method == "POST" and form.is_valid():

        role_name = form.cleaned_data["name"]

        if (
            not request.user.is_superuser
            and role_name == ADMIN_GROUP_NAME
        ):

            form.add_error(
                "name",
                "Only superusers can use this role name."
            )

        else:

            updated_role = form.save()

            messages.success(
                request,
                f"Role '{updated_role.name}' updated successfully."
            )

            return redirect(
                "accounts:role_list"
            )

    return render(
        request,
        "accounts/role_form.html",
        {
            "form": form,
            "page_title": f"Edit Role: {role.name}",
            "submit_label": "Save Role",
            "role": role
        }
    )
