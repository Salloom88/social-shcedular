from django.db import migrations


def set_site(apps, schema_editor):
    Site = apps.get_model("sites", "Site")
    Site.objects.update_or_create(
        id=1,
        defaults={"domain": "socialoman.com", "name": "SocialOman"},
    )


def reset_site(apps, schema_editor):
    Site = apps.get_model("sites", "Site")
    Site.objects.update_or_create(
        id=1,
        defaults={"domain": "studio.brightbean.xyz", "name": "Brightbean"},
    )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_add_review_banner_dismissed_at"),
    ]
    operations = [migrations.RunPython(set_site, reset_site)]
