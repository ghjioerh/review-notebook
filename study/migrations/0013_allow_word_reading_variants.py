from importlib import import_module

from django.db import migrations


prevent_duplicates = import_module(".0009_prevent_duplicate_kanji_spellings", __package__).prevent_duplicates


def check_word_and_reading(*, update=False):
    old_guard = prevent_duplicates("study_kanjiword", "word", update=update)
    action = "update" if update else "insert"
    trigger = f"study_kanjiword_word_guard_{action}"
    event = "UPDATE OF word, reading" if update else "INSERT"
    changed = "(NEW.word <> OLD.word OR NEW.reading <> OLD.reading) AND " if update else ""
    sql = f"""
        CREATE TRIGGER {trigger}
        BEFORE {event} ON study_kanjiword
        FOR EACH ROW
        WHEN {changed}EXISTS (
            SELECT 1 FROM study_kanjiword WHERE word = NEW.word AND reading = NEW.reading
        )
        BEGIN
            SELECT RAISE(ABORT, 'duplicate study_kanjiword spelling and reading');
        END
    """
    return migrations.RunSQL(
        sql=[old_guard.reverse_sql, sql],
        reverse_sql=[old_guard.reverse_sql, *old_guard.sql],
    )


class Migration(migrations.Migration):
    dependencies = [("study", "0012_remove_wse_lesson")]

    operations = [check_word_and_reading(), check_word_and_reading(update=True)]
