from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0010_bulkseniorimport_seniorinvitation"),
    ]

    operations = [
        migrations.AddField(
            model_name="seniorinvitation",
            name="delivery_provider",
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.AddField(
            model_name="seniorinvitation",
            name="provider_message_id",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="seniorinvitation",
            name="delivery_uncertain",
            field=models.BooleanField(default=False),
        ),
    ]
