from django.urls import path

from . import views_admin

app_name = "billing_admin"

urlpatterns = [
    path("", views_admin.plans_list, name="plans"),
    path("plans/new/", views_admin.plan_create, name="plan_create"),
    path("plans/<uuid:plan_id>/", views_admin.plan_edit, name="plan_edit"),
    path("gateways/", views_admin.gateways_list, name="gateways"),
    path("gateways/<str:code>/", views_admin.gateway_edit, name="gateway_edit"),
    path("subscriptions/", views_admin.subscriptions_list, name="subscriptions"),
    path("subscriptions/<uuid:subscription_id>/override/", views_admin.subscription_override, name="subscription_override"),
    path("payments/", views_admin.payments_list, name="payments"),
    path("payments/<uuid:payment_id>/review/", views_admin.payment_review, name="payment_review"),
]
