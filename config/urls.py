
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from accounts import views as account_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
    "accounts/signup/",
    account_views.signup,
    name="signup",
),


    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html"
        ),
        name="login"
    ),

    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),

   
    # NIRMANIX AI Assistant
    path("assistant/", include("ai_assistant.urls")),

    # Employee & Role Management
    path(
        "user-management/",
        include("accounts.urls")
    ),

    # Manufacturing ERP
    path("", include("manufacturing.urls")),
]

