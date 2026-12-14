from django import forms

from .models import GatewayCredential

_KEY_HINTS = {
    "paymob": "api_key, integration_id, iframe_id, hmac_secret",
    "paypal": "client_id, client_secret, webhook_id",
    "thawani": "secret_key, publishable_key",
    "bank_transfer": "(no keys — use the Instructions field instead)",
}

CONFIG_HELP = "JSON object of gateway credentials. Required keys per gateway: " + "; ".join(
    f"{gw} — {hint}" for gw, hint in _KEY_HINTS.items()
)


class GatewayCredentialAdminForm(forms.ModelForm):
    # EncryptedJSONField is a bare TextField at the DB layer; without this the
    # admin would render/parse it as plain text instead of real JSON, and a
    # no-edit save would store a corrupt JSON-encoded string.
    config = forms.JSONField(required=False, widget=forms.Textarea(attrs={"rows": 6, "cols": 60}), help_text=CONFIG_HELP)

    class Meta:
        model = GatewayCredential
        fields = ("gateway", "is_enabled", "is_sandbox", "config", "instructions")

    def clean_config(self):
        data = self.cleaned_data.get("config")
        if data in (None, ""):
            return {}
        if not isinstance(data, dict):
            raise forms.ValidationError("Config must be a JSON object, e.g. {\"api_key\": \"...\"}.")
        return data
