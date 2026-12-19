from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class BootstrapFormMixin:
    def apply_bootstrap_classes(self):
        for field in self.fields.values():
            widget = field.widget

            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.SelectMultiple):
                widget.attrs.setdefault("class", "form-select")
                widget.attrs.setdefault("size", "8")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")


class EmployeeCreateForm(BootstrapFormMixin, forms.ModelForm):
    role = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        label="Employee Role",
        help_text="Select one primary role.",
    )

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(),
    )

    password2 = forms.CharField(
        label="Confirm Password",
        strip=False,
        widget=forms.PasswordInput(),
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, allowed_roles=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = (
            allowed_roles
            if allowed_roles is not None
            else Group.objects.none()
        )
        self.apply_bootstrap_classes()

    def clean_password1(self):
        password = self.cleaned_data.get("password1")
        if password:
            validate_password(password, self.instance)
        return password

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Passwords do not match.")

        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])

        if commit:
            user.save()
            user.groups.set([self.cleaned_data["role"]])

        return user


class EmployeeUpdateForm(BootstrapFormMixin, forms.ModelForm):
    role = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        required=False,
        label="Employee Role",
    )

    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "is_active",
        )

    def __init__(self, *args, allowed_roles=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = (
            allowed_roles
            if allowed_roles is not None
            else Group.objects.none()
        )

        if self.instance and self.instance.pk:
            self.fields["role"].initial = self.instance.groups.first()

        self.apply_bootstrap_classes()

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        is_active = cleaned.get("is_active")

        if (
            is_active
            and self.instance
            and not self.instance.is_superuser
            and not (role or self.instance.groups.exists())
        ):
            self.add_error(
                "role",
                "Assign a role before activating this account.",
            )

        return cleaned

    def save(self, commit=True):
        user = super().save(commit=commit)
        role = self.cleaned_data.get("role")

        if commit and role:
            user.groups.set([role])

        return user


class RoleForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Group
        fields = ("name", "permissions")
        widgets = {
            "permissions": forms.SelectMultiple(attrs={"size": 14}),
        }
        labels = {
            "permissions": "Manufacturing Permissions",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["permissions"].queryset = (
            Permission.objects
            .filter(content_type__app_label="manufacturing")
            .select_related("content_type")
            .order_by("content_type__model", "codename")
        )
        self.apply_bootstrap_classes()


class PublicSignupForm(BootstrapFormMixin, forms.ModelForm):
    email = forms.EmailField(
        required=True,
        label="Email address",
    )

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}
        ),
    )

    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}
        ),
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()

    def clean_username(self):
        username = self.cleaned_data["username"].strip()

        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("This username is already in use.")

        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip()

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "An account with this email already exists."
            )

        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")

        if password1:
            try:
                validate_password(password1, self.instance)
            except ValidationError as error:
                self.add_error("password1", error)

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Passwords do not match.")

        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.is_active = False
        user.set_password(self.cleaned_data["password1"])

        if commit:
            user.save()

        return user


class SignupApprovalForm(BootstrapFormMixin, forms.Form):
    role = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        label="Assign role",
        empty_label="Choose a role",
    )

    def __init__(self, *args, available_roles=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = (
            available_roles
            if available_roles is not None
            else Group.objects.none()
        )
        self.apply_bootstrap_classes()