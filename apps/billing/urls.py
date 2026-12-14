from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("", views.billing_settings, name="settings"),
    path("upgrade/", views.upgrade, name="upgrade"),
    path("bank-transfer/", views.bank_transfer_upload, name="bank_transfer_upload"),
    path("return/paypal/", views.checkout_return_paypal, name="return_paypal"),
    path("return/thawani/", views.checkout_return_thawani, name="return_thawani"),
]
