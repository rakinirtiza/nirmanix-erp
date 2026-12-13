
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class BootstrapFormMixin:

    def apply_bootstrap_classes(self):

        for field in self.fields.values():

            widget = field.widget

            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault(
                    "class", "form-check-input"
                )

            elif isinstance(widget, forms.SelectMultiple):
                widget.attrs.setdefault(
                    "class", "form-select"
                )
                widget.attrs.setdefault("size", "8")

            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault(
                    "class", "form-select"
                )

            else:
                widget.attrs.setdefault(
                    "class", "form-control"
                )


class EmployeeCreateForm(
    BootstrapFormMixin,
    forms.ModelForm
):

    role = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        label="Employee Role",
        help_text="Select one primary role."
    )

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput()
    )

    password2 = forms.CharField(
        label="Confirm Password",
        strip=False,
        widget=forms.PasswordInput()
    )

    class Meta:

        model = User

        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
        )

    def __init__(
        self,
        *args,
        allowed_roles=None,
        **kwargs
    ):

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

            self.add_error(
                "password2",
                "Passwords do not match."
            )

        return cleaned

    def save(self, commit=True):

        user = super().save(commit=False)

        user.set_password(
            self.cleaned_data["password1"]
        )

        if commit:

            user.save()

            role = self.cleaned_data["role"]

            user.groups.set([role])

        return user


class EmployeeUpdateForm(
    BootstrapFormMixin,
    forms.ModelForm
):

    role = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        required=False,
        label="Employee Role"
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

    def __init__(
        self,
        *args,
        allowed_roles=None,
        **kwargs
    ):

        super().__init__(*args, **kwargs)

        self.fields["role"].queryset = (
            allowed_roles
            if allowed_roles is not None
            else Group.objects.none()
        )

        if self.instance and self.instance.pk:

            self.fields["role"].initial = (
                self.instance.groups.first()
            )

        self.apply_bootstrap_classes()

    def save(self, commit=True):

        user = super().save(commit=commit)

        role = self.cleaned_data.get("role")

        if commit and role:

            user.groups.set([role])

        return user


class RoleForm(
    BootstrapFormMixin,
    forms.ModelForm
):

    class Meta:

        model = Group

        fields = (
            "name",
            "permissions",
        )

        widgets = {
            "permissions": forms.SelectMultiple(
                attrs={"size": 14}
            ),
        }

        labels = {
            "permissions": "Manufacturing Permissions"
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["permissions"].queryset = (
            Permission.objects
            .filter(
                content_type__app_label="manufacturing"
            )
            .select_related("content_type")
            .order_by(
                "content_type__model",
                "codename"
            )
        )

        self.apply_bootstrap_classes()
