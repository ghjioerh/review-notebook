from importlib import import_module

from django.db import migrations


check_word_and_reading = import_module(".0013_allow_word_reading_variants", __package__).check_word_and_reading


def strip_parentheses(column):
    for character in "()（）":
        column = f"REPLACE({column}, '{character}', '')"
    return column


def check_word_and_reading_without_parentheses(*, update=False):
    previous_sql = check_word_and_reading(update=update).sql
    drop_guard, create_guard = previous_sql
    new_reading = strip_parentheses("NEW.reading")
    create_guard = create_guard.replace("reading = NEW.reading", f"{strip_parentheses('reading')} = {new_reading}")
    create_guard = create_guard.replace("NEW.reading <> OLD.reading", f"{new_reading} <> {strip_parentheses('OLD.reading')}")
    return migrations.RunSQL(
        sql=[drop_guard, create_guard],
        reverse_sql=previous_sql,
    )


class Migration(migrations.Migration):
    dependencies = [("study", "0013_allow_word_reading_variants")]

    operations = [
        check_word_and_reading_without_parentheses(),
        check_word_and_reading_without_parentheses(update=True),
    ]
