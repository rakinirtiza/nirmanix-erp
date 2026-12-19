
from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [

    path(
        "users/",
        views.employee_list,
        name="employee_list"
    ),

    path(
        "users/add/",
        views.employee_create,
        name="employee_create"
    ),

    path(
        "users/<int:pk>/edit/",
        views.employee_edit,
        name="employee_edit"
    ),

    path(
        "users/<int:pk>/toggle-active/",
        views.employee_toggle_active,
        name="employee_toggle_active"
    ),

    path(
        "users/<int:pk>/reset-password/",
        views.employee_reset_password,
        name="employee_reset_password"
    ),

    path(
        "roles/",
        views.role_list,
        name="role_list"
    ),

    path(
        "roles/add/",
        views.role_create,
        name="role_create"
    ),

    path(
        "roles/<int:pk>/edit/",
        views.role_edit,
        name="role_edit"
    ),

    path(
    "pending-approvals/",
    views.pending_approvals,
    name="pending_approvals",
),
path(
    "pending-approvals/<int:pk>/approve/",
    views.approve_signup,
    name="approve_signup",
),

]
