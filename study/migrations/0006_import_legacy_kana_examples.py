import re
from unicodedata import normalize

from django.db import migrations


WORD_WITH_READING = re.compile(
    r"(?P<word>[㐀-䶿一-鿿ぁ-ゖァ-ヺ々〆〇ー]+)\s*"
    r"\(\s*(?P<reading>[ぁ-ゖゝゞー]+)\s*\)(?:\s*·\s*[^()]+)?"
)


def copy_legacy_examples(apps, schema_editor):
    daily_kanji = apps.get_model("study", "DailyKanji")
    daily_example = apps.get_model("study", "DailyKanjiExample")
    word_limit = daily_example._meta.get_field("word").max_length
    reading_limit = daily_example._meta.get_field("reading").max_length
    database = schema_editor.connection.alias
    legacy_records = daily_kanji.objects.using(database).exclude(example="").values_list("pk", "example")
    for kanji_id, text in legacy_records.iterator():
        match = WORD_WITH_READING.fullmatch(normalize("NFKC", text).strip())
        if match and len(match["word"]) <= word_limit and len(match["reading"]) <= reading_limit:
            daily_example.objects.using(database).get_or_create(
                kanji_id=kanji_id, word=match["word"], reading=match["reading"],
            )


class Migration(migrations.Migration):
    dependencies = [
        ("study", "0005_daily_kanji_examples"),
    ]

    operations = [
        migrations.RunPython(copy_legacy_examples, migrations.RunPython.noop),
    ]
