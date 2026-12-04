import re
from unicodedata import normalize

from django.db import migrations, models


LEGACY_WORD = re.compile(
    r"(?P<word>[^()\s]+)\s*\(\s*(?P<reading>[ぁ-ゖゝゞー]+)\s*\)\s*·\s*(?P<meaning>[^()]+)"
)


def copy_legacy_meanings(apps, schema_editor):
    daily_kanji = apps.get_model("study", "DailyKanji")
    daily_example = apps.get_model("study", "DailyKanjiExample")
    database = schema_editor.connection.alias
    meaning_limit = daily_example._meta.get_field("meaning").max_length
    legacy = daily_kanji.objects.using(database).exclude(example="").values_list("pk", "example")
    for kanji_id, text in legacy.iterator():
        match = LEGACY_WORD.fullmatch(normalize("NFKC", text).strip())
        if match is None:
            continue
        meaning = match["meaning"].strip()
        if len(meaning) <= meaning_limit and re.search(r"[가-힣]", meaning):
            daily_example.objects.using(database).filter(
                kanji_id=kanji_id, word=match["word"], reading=match["reading"], meaning="",
            ).update(meaning=meaning)


class Migration(migrations.Migration):
    dependencies = [
        ("study", "0006_import_legacy_kana_examples"),
    ]

    operations = [
        migrations.AddField(
            model_name="dailykanjiexample",
            name="meaning",
            field=models.CharField("한국어 뜻", default="", max_length=200),
            preserve_default=False,
        ),
        migrations.RunPython(copy_legacy_meanings, migrations.RunPython.noop),
    ]
