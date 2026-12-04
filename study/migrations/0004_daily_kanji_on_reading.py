from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("study", "0003_daily_kanji"),
    ]

    operations = [
        migrations.AddField(
            model_name="dailykanji",
            name="japanese_on_reading",
            field=models.CharField("일본어 음독", max_length=160, default=""),
            preserve_default=False,
        ),
    ]
