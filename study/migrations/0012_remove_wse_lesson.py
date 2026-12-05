from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("study", "0011_wse_lesson")]

    operations = [
        # Remove the model from the app while retaining any saved lessons in SQLite.
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="WSELesson")],
        ),
    ]
