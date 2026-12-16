import logging

from django.urls import reverse_lazy
from django.views.generic import FormView
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.forms import UserCreationForm as DjangoUserCreationForm
from django.core.mail import send_mail
from django.contrib.auth.mixins import LoginRequiredMixin
from django.forms import inlineformset_factory


from . import models

logger = logging.getLogger(__name__)


class PlusMinusNumberInput(forms.NumberInput):
    template_name = "widget/plusminusnumber.html"

    def __init__(self, attrs=None):
        attrs = attrs or {}
        attrs.setdefault("class", "form-control quantity-number")
        attrs.setdefault("min", "1")
        super().__init__(attrs=attrs)


class UserLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Email address"
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "placeholder": "Your email"}
        )
        self.fields["password"].widget.attrs["class"] = "form-control"


class ContactForm(forms.Form):
    name = forms.CharField(
        label="Your name",
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Your full name"})
    )
    message = forms.CharField(
        max_length=600,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "How can we help you?"})
    )

    def send_mail(self):
        logger.info("Sending email to customer service")
        message = "From: {0}\n{1}".format(
            self.cleaned_data["name"],
            self.cleaned_data["message"],
        )
        send_mail(
            "Site message",
            message,
            "site@booktime.domain",
            ["customerservice@booktime.domain"],
            fail_silently=False,
        )


class UserCreationForm(DjangoUserCreationForm):
    class Meta(DjangoUserCreationForm.Meta):
        model = models.User
        fields = ("email",)
        field_classes = {"email": forms.EmailField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update(
            {"class": "form-control", "placeholder": "Your email"}
        )
        for field_name in ("password1", "password2"):
            self.fields[field_name].help_text = ""
            self.fields[field_name].widget.attrs["class"] = "form-control"

    def send_mail(self):
        logger.info(
            "Sending signup email for email=%s",
            self.cleaned_data["email"],
        )
        send_mail(
            "Welcome to PS STORE",
            "Welcome {}".format(self.cleaned_data["email"]),
            "site@booktime.domain",
            [self.cleaned_data["email"]],
            fail_silently=False,
        )


BasketLineFormSet = inlineformset_factory(
    models.Basket,
    models.BasketLine,
    fields=("quantity",),
    extra=0,
    can_delete=True,
    widgets={
        "quantity": PlusMinusNumberInput(),
    },
)
class AddressSelectionForm(forms.Form):
    billing_address = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={"class": "form-select"})
    )
    shipping_address = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        queryset = models.Address.objects.filter(user=user)
        self.fields["billing_address"].queryset = queryset
        self.fields["shipping_address"].queryset = queryset


class AddressForm(forms.ModelForm):
    class Meta:
        model = models.Address
        fields = [
            "name",
            "address1",
            "address2",
            "zip_code",
            "city",
            "country",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"
