from importlib import import_module

from django.db import migrations, models


def copy_saved_examples(apps, schema_editor):
    example = apps.get_model("study", "DailyKanjiExample")
    word = apps.get_model("study", "KanjiWord")
    database = schema_editor.connection.alias
    words = word.objects.using(database)
    existing = set(words.order_by().values_list("word", flat=True))
    complete_examples = (
        example.objects.using(database).exclude(meaning="").exclude(reading="")
        .order_by("-kanji__date", "-pk").values_list("word", "reading", "meaning", "kanji__date")
    )
    additions = []
    for spelling, reading, meaning, date in complete_examples.iterator():
        if spelling in existing:
            continue
        additions.append(word(word=spelling, reading=reading, meaning=meaning, date=date))
        existing.add(spelling)
    words.bulk_create(additions)


def remove_guard(guard):
    return migrations.RunSQL(sql=guard.reverse_sql, reverse_sql=guard.sql)


prevent_duplicates = import_module(".0009_prevent_duplicate_kanji_spellings", __package__).prevent_duplicates
insert_guard = prevent_duplicates("study_kanjiword", "word")
update_guard = prevent_duplicates("study_kanjiword", "word", update=True)


class Migration(migrations.Migration):
    dependencies = [("study", "0009_prevent_duplicate_kanji_spellings")]

    # SQLite rebuilds the word table on field changes. Restore its duplicate checks afterward.
    operations = [
        remove_guard(insert_guard),
        remove_guard(update_guard),
        migrations.AlterField(
            model_name="kanjiword", name="word",
            field=models.CharField("한자 단어", max_length=120),
        ),
        migrations.AlterField(
            model_name="kanjiword", name="reading",
            field=models.CharField("히라가나 표기", max_length=160),
        ),
        insert_guard,
        update_guard,
        migrations.RunPython(copy_saved_examples, migrations.RunPython.noop),
    ]
