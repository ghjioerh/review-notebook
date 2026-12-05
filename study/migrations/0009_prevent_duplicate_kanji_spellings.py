from django.db import migrations, models


def prevent_duplicates(table, column, *, update=False):
    # Keep earlier duplicate records editable while rejecting new duplicate spellings.
    action = "update" if update else "insert"
    trigger = f"{table}_{column}_guard_{action}"
    event = f'UPDATE OF "{column}"' if update else "INSERT"
    spelling_changed = f'NEW."{column}" <> OLD."{column}" AND ' if update else ""
    return migrations.RunSQL(
        sql=[f"""
            CREATE TRIGGER "{trigger}"
            BEFORE {event} ON "{table}"
            FOR EACH ROW
            WHEN {spelling_changed}EXISTS (
                SELECT 1 FROM "{table}" WHERE "{column}" = NEW."{column}"
            )
            BEGIN
                SELECT RAISE(ABORT, 'duplicate {table}.{column}');
            END
        """],
        reverse_sql=f'DROP TRIGGER "{trigger}"',
    )


class Migration(migrations.Migration):
    dependencies = [("study", "0008_word_entry_labels")]

    operations = [
        migrations.AddIndex(
            model_name="dailykanji",
            index=models.Index(fields=["character"], name="daily_kanji_character_idx"),
        ),
        prevent_duplicates("study_dailykanji", "character"),
        prevent_duplicates("study_dailykanji", "character", update=True),
        prevent_duplicates("study_kanjiword", "word"),
        prevent_duplicates("study_kanjiword", "word", update=True),
    ]
